import os
import socket
import platform

import cv2
import numpy as np
from PIL import Image
from Crypto.PublicKey import RSA
from Crypto.Cipher import PKCS1_OAEP


def _ensure_zbar_on_macos() -> None:
    """
    Help pyzbar find Homebrew-installed zbar on macOS.

    This adjusts DYLD_FALLBACK_LIBRARY_PATH to include common Homebrew locations
    before pyzbar tries to load the zbar shared library.
    """
    if platform.system() != "Darwin":
        return

    # Common Homebrew install locations for libzbar.dylib
    candidate_dirs = [
        "/opt/homebrew/opt/zbar/lib",
        "/opt/homebrew/lib",
        "/usr/local/opt/zbar/lib",
        "/usr/local/lib",
        "/opt/homebrew/Cellar/zbar/0.23.93_2/lib",
    ]

    existing = os.environ.get("DYLD_FALLBACK_LIBRARY_PATH", "")
    paths = [p for p in existing.split(":") if p]

    updated = False
    for d in candidate_dirs:
        if os.path.isdir(d) and d not in paths:
            paths.append(d)
            updated = True

    if updated:
        os.environ["DYLD_FALLBACK_LIBRARY_PATH"] = ":".join(paths)


_ensure_zbar_on_macos()

try:
    from pyzbar.pyzbar import decode
except ImportError:
    # If zbar was not found on first import attempt, try once more after
    # ensuring the library search path is updated on macOS.
    _ensure_zbar_on_macos()
    from pyzbar.pyzbar import decode


def load_upi_public_key():
    with open("upi_public.pem", "rb") as f:
        key = RSA.import_key(f.read())
    return PKCS1_OAEP.new(key)

# --- Configuration ---
# By default, talk to a UPI machine running on the same machine.
upi_ip = '127.0.0.1'      # IP address of the UPI machine
upi_port = 5001           # Port the UPI machine is listening on


def _decode_qr_from_image(image):
    """
    Decode a QR code from a given image using pyzbar.

    The image can be a NumPy array (as returned by OpenCV) or a PIL Image.
    """
    if image is None:
        return None

    # Convert OpenCV image (BGR) to PIL Image if needed
    if isinstance(image, np.ndarray):
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        image = Image.fromarray(image)

    barcodes = decode(image)
    if not barcodes:
        return None
    return barcodes[0].data.decode("utf-8")


# --- QR Scanner ---
def scan_qr_code():
    cap = cv2.VideoCapture(0)
    decoded_data = None

    print("Opening camera. Scan the merchant's QR code. Press 'q' to quit.")

    while True:
        ret, frame = cap.read()
        if not ret:
            print("Failed to grab frame.")
            break

        decoded_data = _decode_qr_from_image(frame)
        if decoded_data:
            print("QR Code Data:", decoded_data)
            cap.release()
            cv2.destroyAllWindows()
            return decoded_data

        cv2.imshow("QR Scanner - Press 'q' to quit", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()

    # Fallback for environments without a working camera: try merchant_qr.png
    fallback_path = "merchant_qr.png"
    if os.path.exists(fallback_path):
        print(f"No QR scanned from camera. Trying fallback image '{fallback_path}'.")
        img = cv2.imread(fallback_path)
        decoded_data = _decode_qr_from_image(img)
        if decoded_data:
            print("QR Code Data from image:", decoded_data)
            return decoded_data

    return None

# --- Main Workflow ---
def main():
    qr_data = scan_qr_code()
    if not qr_data:
        print("No QR code scanned. Exiting.")
        return

    try:
        # Connect to UPI machine
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.connect((upi_ip, upi_port))
        print("Connected to UPI Machine.")

        print("The vmid read from qr code is:", qr_data)

        # User inputs
        mmid = input("Enter your MMID: ").strip()
        pin = input("Enter your PIN: ").strip()
        amount = input("Enter amount to pay: ").strip()

        # Construct message
        message = f"MMID={mmid};PIN={pin};AMOUNT={amount};QR={qr_data}"
        #message_encoded = encrypt_mid(message)
        #timestamp = message_encoded["timestamp"]
        #message_send = message_encoded["vmid"]

        #final_message = f"{message_send}|{timestamp}"

        cipher = load_upi_public_key()
        encrypted_data = cipher.encrypt(message.encode())


        sock.send(encrypted_data)

        # Get response
        response = sock.recv(4096).decode()
        print("Transaction status from UPI Machine:", response)

    except Exception as e:
        print("Failed to complete transaction:", e)

    finally:
        sock.close()

# --- Run ---
if __name__ == "__main__":
    main()



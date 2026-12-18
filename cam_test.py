import cv2, sys

cap = cv2.VideoCapture(0)
if not cap.isOpened():
    print("Camera did not open. Check permissions: System Settings > Privacy & Security > Camera.")
    sys.exit(1)

ret, frame = cap.read()
cap.release()

if not ret or frame is None:
    print("Opened but no frame returned.")
    sys.exit(1)

cv2.imwrite("cam_frame.png", frame)
print(f"Saved cam_frame.png — {frame.shape[1]}x{frame.shape[0]}")

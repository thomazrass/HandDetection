import cv2
import time
import numpy as np
import HandTrackingModule as htm
import subprocess
import warnings
warnings.filterwarnings("ignore", category=UserWarning)

wCam, hCam = 640, 480

cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
cap.set(3, wCam)
cap.set(4, hCam)

pTimeFPS = 0
pTimeVol = 0
pTimeSys = 0

lastVol = 0
volBar = 400
minVol = 0
maxVol = 100
minHand = 30
maxHand = 180
prevLength = 0

detector = htm.handDetector(detectionCon=0.7, maxHands=1)

systemVol = 0

while True:
    success, img = cap.read()
    img = cv2.flip(img, 1)

    img = detector.findHands(img)
    lmList, bbox = detector.findPosition(img, drawLandmarks=True, drawBox=False)

    vol = lastVol  # fallback

    if len(lmList) != 0:

        area = (bbox[2] - bbox[0]) * (bbox[3] - bbox[1]) // 100

        if 100 < area < 1100:

            length, img, lineInfo = detector.findDistance(4, 8, img)

            length = prevLength * 0.7 + length * 0.3
            prevLength = length

            vol = np.interp(length, [minHand, maxHand], [minVol, maxVol])
            vol = int(vol)
            vol = round(vol / 5) * 5

            volBar = np.interp(length, [minHand, maxHand], [400, 150])
            volBar = int(volBar)

            fingers = detector.fingersUp()

            if fingers[4]:
                currentTime = time.time()
                if (currentTime - pTimeVol) > 0.08:
                    subprocess.run(
                        ["osascript", "-e", f"set volume output volume {vol}"]
                    )
                    lastVol = vol
                    pTimeVol = currentTime

    currentTime = time.time()
    if currentTime - pTimeSys > 0.2:
        result = subprocess.run(
            ["osascript", "-e", "output volume of (get volume settings)"],
            capture_output=True,
            text=True
        )

        try:
            systemVol = int(result.stdout.strip())
        except:
            systemVol = lastVol

        pTimeSys = currentTime

    # UI
    cv2.rectangle(img, (50, 150), (85, 400), (0, 255, 0), 1)
    cv2.rectangle(img, (50, volBar), (85, 400), (0, 255, 0), cv2.FILLED)

    cv2.putText(img, f'Gesture Volume: {vol}%', (40, 100),
                cv2.FONT_HERSHEY_PLAIN, 2, (0, 255, 255), 2)

    cv2.putText(img, f'System Volume: {systemVol}%', (40, 130),
                cv2.FONT_HERSHEY_PLAIN, 2, (255, 255, 0), 2)

    cTimeFPS = time.time()
    fps = 1/(cTimeFPS - pTimeFPS)
    pTimeFPS = cTimeFPS

    cv2.putText(img, f'FPS: {int(fps)}', (40, 50),
                cv2.FONT_HERSHEY_PLAIN, 2, (0, 255, 255), 2)

    cv2.imshow("Image", img)
    cv2.waitKey(1)
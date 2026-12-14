import cv2 as cv

camera = cv.VideoCapture(0)
photo_numero = 1

while True:
    ret, image = camera.read()
    if not ret:
        print("Impossible d'accéder à la caméra")
        break

    cv.imshow("Appuyez sur ESPACE pour photographier", image)

    touche = cv.waitKey(1)

    if touche == 32:  # Touche ESPACE
        nom = f"photo_{photo_numero}.jpg"
        cv.imwrite(nom, image)
        print(f"Photo enregistrée : {nom}")
        photo_numero += 1

    elif touche == 27:  # Touche ÉCHAP
        break

camera.release()
cv.destroyAllWindows()
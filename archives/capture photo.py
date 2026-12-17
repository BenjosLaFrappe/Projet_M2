import cv2 as cv

camera = cv.VideoCapture(1)
photo_numero = 1

while True:
    ret, image = camera.read()
    if not ret:
        print("probleme caméra")
        break

    cv.imshow("espace pour photographier", image)

    touche = cv.waitKey(1)

    if touche == 32: 
        nom = f"photo_{photo_numero}.jpg"
        cv.imwrite(nom, image)
        print(f"Photo enregistrée : {nom}")
        photo_numero += 1

    elif touche == 27:
        break

    
camera.release()
cv.destroyAllWindows()
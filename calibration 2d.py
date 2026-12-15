import numpy as np
import cv2 as cv
import glob

# termination criteria
criteria = (cv.TERM_CRITERIA_EPS + cv.TERM_CRITERIA_MAX_ITER, 30, 0.001)

# prepare object points, li ke (0,0,0), (1,0,0), (2,0,0) ....,(6,5,0)
objp = np.zeros((6*10,3), np.float32)
objp[:,:2] = np.mgrid[0:6,0:10].T.reshape(-1,2)

# Arrays to store object points and image points from all the images.
objpoints = [] # 3d point in real world space
imgpoints = [] # 2d points in image plane.

images = glob.glob('*.jpg')

for fname in images:
    print(fname)
    img = cv.imread(fname)
    gray = cv.cvtColor(img, cv.COLOR_BGR2GRAY)

    # Find the chess board corners
    ret, corners = cv.findChessboardCorners(gray, (6,10), None)

    # If found, add object points, image points (after refining them)
    if ret == True:
        objpoints.append(objp)

        corners2 = cv.cornerSubPix(gray,corners, (11,11), (-1,-1), criteria)
        imgpoints.append(corners2)
        print(objpoints)
        print(imgpoints)

        # Draw and display the corners
        cv.drawChessboardCorners(img, (6,10), corners2, ret)
        cv.imshow('img', img)
        cv.waitKey(2000)

ret, mtx, dist, rvecs, tvecs = cv.calibrateCamera(objpoints, imgpoints, gray.shape[::-1], None, None)
for fname in images:
    img = cv.imread(fname)
    h,  w = img.shape[:2]
    newcameramtx, roi = cv.getOptimalNewCameraMatrix(mtx, dist, (w,h), 1, (w,h))
<<<<<<< HEAD
    print(roi)
    # undistort
    mapx, mapy = cv.initUndistortRectifyMap(mtx, dist, None, newcameramtx, (w,h), 5)
    dst = cv.remap(img, mapx, mapy, cv.INTER_LINEAR)

    # crop the image
    #x, y, w, h = roi
  
    x, y = 0, 0
    dst = dst[y:y+h, x:x+w]
    cv.imwrite(f'calibresult[{fname}].png', dst)
    cv.imshow('calibresult', dst)
    cv.waitKey(5000)

cv.destroyAllWindows()
=======

    mapx, mapy = cv.initUndistortRectifyMap(mtx, dist, None, newcameramtx, (w,h), 5)
    dst = cv.remap(img, mapx, mapy, cv.INTER_LINEAR)
    x, y = 0, 0
    # crop the image
    #x, y, w, h = roi
    dst = dst[y:y+h, x:x+w]
    cv.imwrite(f'calibresult{fname}.png', dst)
    cv.imshow('calibresult', dst)
    cv.waitKey(5000)
>>>>>>> 2ef0b9c83517aad0b7811624779b2ec44e6f0c3a

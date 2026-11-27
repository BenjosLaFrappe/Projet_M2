import numpy as np


class KalmanFilter(object):
    def __init__(self, dt, point):
        self.dt = dt

        # Vecteur d'etat initial
        self.E = np.matrix([[point[0]], [point[1]], [0], [0]], dtype=float)

        # Matrice de transition
        self.A = np.matrix([[1, 0, self.dt, 0],
                            [0, 1, 0, self.dt],
                            [0, 0, 1, 0],
                            [0, 0, 0, 1]], dtype=float)

        # Matrice d'observation
        self.H = np.matrix([[1, 0, 0, 0],
                            [0, 1, 0, 0]], dtype=float)

        # Bruit du modele
        self.Q = np.matrix([[1, 0, 0, 0],
                            [0, 1, 0, 0],
                            [0, 0, 1, 0],
                            [0, 0, 0, 1]], dtype=float)

        # Bruit de mesure
        self.R = np.matrix([[1, 0],
                            [0, 1]], dtype=float)

        # Covariance initiale
        self.P = np.matrix(np.diag([1, 1, 1000, 1000]), dtype=float)

    def set_dt(self, dt):
        # Met a jour le pas de temps reel entre deux images
        self.dt = dt
        self.A[0, 2] = dt
        self.A[1, 3] = dt

    def predict(self):
        self.E = np.dot(self.A, self.E)
        # Calcul de la covariance de l'erreur
        self.P = np.dot(np.dot(self.A, self.P), self.A.T) + self.Q
        return self.E

    def update(self, z):
        # Calcul du gain de Kalman
        S = np.dot(self.H, np.dot(self.P, self.H.T)) + self.R
        K = np.dot(np.dot(self.P, self.H.T), np.linalg.inv(S))

        # Correction / innovation 
        self.E = self.E + np.dot(K, (z - np.dot(self.H, self.E)))
        I = np.eye(self.H.shape[1])
        self.P = (I - (K * self.H)) * self.P

        return self.E

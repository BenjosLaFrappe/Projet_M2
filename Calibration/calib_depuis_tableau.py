# -*- coding: utf-8 -*-
"""
calib_depuis_tableau.py -- calcule la conversion caméra 3D -> base Kinova à partir de TON tableau.
(numpy requis, aucun matériel nécessaire)

1) Remplis POINTS (points d'ajustement) et VALIDATION (points mesurés à part, non utilisés pour le calcul).
   Une ligne = (robot_x, robot_y, robot_z, cam_x, cam_y, cam_z), en mètres :
     - robot_* : position de l'outil lue avec pilotage_kinova_pince_calib.py (commande p)
     - cam_*   : position de la balle donnée par camera_balle_rouge.py (repère x droite, y haut, z avant)
2) Lance :  python calib_depuis_tableau.py            (modèle rigide, recommandé)
            python calib_depuis_tableau.py --model affine
3) Si le verdict est ACCEPTE, colle les blocs affichés dans KINOVA py32 35.py.

Hypothèse : l'orientation de l'outil est restée la même pour tous les points (seulement des translations).
"""
import argparse
import sys

import numpy as np

# ------------------------------------------------------------------
# TON TABLEAU (mètres)
# ------------------------------------------------------------------
POINTS = [
    # (robot_x, robot_y, robot_z,   cam_x, cam_y, cam_z)
    # (0.5000, -0.4000, 0.3000,   0.0500, -0.0200, 0.4000),
]

VALIDATION = [
    # même format ; 5 à 6 points différents de ceux de POINTS
]

# Critères d'acceptation (proposition de départ, à valider avec l'équipe ; seuil d'arrêt du bras : 40 mm)
SEUIL_RMS_MM = 10.0
SEUIL_MAX_MM = 20.0

# Ancienne calibration (pour comparaison)
OLD_A = np.array([[0.92638889, -0.02326389, -0.02916667],
                  [0.00986111, 0.60420139, 0.72541667],
                  [0.11076389, 0.79314236, -0.59479167]])
OLD_T = np.array([0.53871528, -0.38855903, 0.54544965])

# repère Camera3D (x droite, y haut, z avant) -> repère ZED (X droite, Y avant, Z haut) : (X,Y,Z) = (x, z, y)
S = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, 1.0, 0.0]])


def kabsch(P, Q):
    pc, qc = P.mean(axis=0), Q.mean(axis=0)
    U, _, Vt = np.linalg.svd((P - pc).T @ (Q - qc))
    d = np.sign(np.linalg.det(Vt.T @ U.T))
    R = Vt.T @ np.diag([1.0, 1.0, d]) @ U.T
    return R, qc - R @ pc


def fit_rigid(cam, rob):
    """Rotation + translation ajustées en repère ZED (repère droit), recomposées avec la permutation d'axes."""
    R, t = kabsch(cam @ S.T, rob)
    return R @ S, t


def fit_affine(cam, rob):
    X = np.hstack([cam, np.ones((len(cam), 1))])
    M = np.linalg.lstsq(X, rob, rcond=None)[0]
    return M[:3].T, M[3]


def predict(A, t, cam):
    return cam @ A.T + t


def stats(err):
    n = np.linalg.norm(err, axis=1)
    return float(np.sqrt(np.mean(n ** 2))), float(n.max()), err.mean(axis=0)


def loo(fn, cam, rob):
    e = []
    for i in range(len(cam)):
        m = np.arange(len(cam)) != i
        A, t = fn(cam[m], rob[m])
        e.append(predict(A, t, cam[i:i + 1])[0] - rob[i])
    return np.array(e)


def ligne(nom, err):
    rms, mx, b = stats(err)
    print("  {:<24s} RMS {:6.1f} mm | max {:6.1f} mm | biais ({:+.1f}, {:+.1f}, {:+.1f}) mm".format(
        nom, rms * 1000, mx * 1000, *(b * 1000)))


def decouper(tab):
    a = np.array(tab, dtype=float).reshape(-1, 6)
    return a[:, 3:], a[:, :3]          # cam, robot


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=["rigid", "affine"], default="rigid")
    args = ap.parse_args()

    if len(POINTS) < 4:
        sys.exit("Remplis POINTS dans le script (au moins 4 points non coplanaires, 15 recommandés).")
    cam, rob = decouper(POINTS)
    n = len(cam)
    print("Points d'ajustement : {} | validation : {}".format(n, len(VALIDATION)))
    if n < 10:
        print("ATTENTION : moins de 10 points, estimation peu fiable.")
    sv = np.linalg.svd(cam - cam.mean(axis=0), compute_uv=False)
    print("Dispersion des points (écarts-types principaux) : {:.0f} / {:.0f} / {:.0f} mm".format(*(sv / np.sqrt(n) * 1000)))
    if sv[2] / sv[0] < 0.2:
        print("ATTENTION : points presque coplanaires, mieux les répartir dans le volume de la sphère.")

    vcam, vrob = decouper(VALIDATION) if len(VALIDATION) else (None, None)
    modeles = {"rigid": fit_rigid, "affine": fit_affine}
    res = {}

    print("\n--- Erreurs 3D dans le repère base Kinova ---")
    print("Ancienne calibration :")
    ligne("sur POINTS", predict(OLD_A, OLD_T, cam) - rob)
    if vcam is not None:
        ligne("sur VALIDATION", predict(OLD_A, OLD_T, vcam) - vrob)
    for nom, fn in modeles.items():
        A, t = fn(cam, rob)
        res[nom] = (A, t)
        print("\nModèle {} :".format(nom))
        ligne("ajustement", predict(A, t, cam) - rob)
        if n >= 6:
            ligne("leave-one-out", loo(fn, cam, rob))
        if vcam is not None:
            ligne("VALIDATION", predict(A, t, vcam) - vrob)
        sing = np.linalg.svd(A, compute_uv=False)
        print("  det(A) = {:+.3f} | valeurs singulières de A : {:.3f} / {:.3f} / {:.3f}".format(
            np.linalg.det(A), *sing))

    A, t = res[args.model]
    print("\n--- Résidus par point (modèle {}) ---".format(args.model))
    r = np.linalg.norm(predict(A, t, cam) - rob, axis=1) * 1000
    rms = float(np.sqrt(np.mean(r ** 2)))
    for i, v in enumerate(r, start=1):
        flag = "   <-- suspect : vérifier la ligne (faute de frappe ? balle bougée ?)" if v > 2.5 * max(rms, 1.0) else ""
        print("  ligne {:2d} : {:6.1f} mm{}".format(i, v, flag))

    if vcam is not None:
        e, label = predict(A, t, vcam) - vrob, "validation"
    else:
        e, label = loo(modeles[args.model], cam, rob), "leave-one-out (pas de jeu de validation)"
    rms_v, max_v, _ = stats(e)
    ok = rms_v * 1000 <= SEUIL_RMS_MM and max_v * 1000 <= SEUIL_MAX_MM
    print("\n--- Verdict ({}) ---".format(args.model))
    print("{} : RMS {:.1f} mm (seuil {:.0f}) | max {:.1f} mm (seuil {:.0f}) -> {}".format(
        label, rms_v * 1000, SEUIL_RMS_MM, max_v * 1000, SEUIL_MAX_MM,
        "ACCEPTE" if ok else "REFUSE : ne pas utiliser sur le robot"))

    print("\n--- À coller dans KINOVA py32 35.py (remplace _CAM_A / _CAM_T) ---\n")
    print("_CAM_A = (")
    for row in A:
        print("    ({:.8f}, {:.8f}, {:.8f}),".format(*row))
    print(")")
    print("_CAM_T = ({:.8f}, {:.8f}, {:.8f})".format(*t))
    src = VALIDATION if len(VALIDATION) else POINTS[:4]
    print("\n--- À coller dans KINOVA py32 35.py (remplace _VALID_POINTS) ---\n")
    print("_VALID_POINTS = (")
    for p in src:
        print("    (({:.4f}, {:.4f}, {:.4f}), ({:.4f}, {:.4f}, {:.4f})),".format(p[3], p[4], p[5], p[0], p[1], p[2]))
    print(")")
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())

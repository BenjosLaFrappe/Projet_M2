# -*- coding: utf-8 -*-
"""
camera_balle_rouge.py -- côté caméra ZED (même environnement Python que Camera3D.py)

Détecte la balle ROUGE posée au bout de la pince et affiche en direct la position de son centre,
dans LE MÊME REPÈRE que celui publié par Camera3D.py sur camera/hand :
    x = droite, y = haut, z = avant (profondeur), en mètres.

Touches :
  ESPACE : enregistrer le point (moyenne de 30 images, bras IMMOBILE) -> affiché + ajouté à points_camera.csv
  N / B  : cible guide suivante / précédente
  M      : afficher / masquer le masque rouge (réglage)
  Q      : quitter

Lancer :  python camera_balle_rouge.py --rayon 0.02        (rayon de la balle en mètres, à mesurer)

Ne pas lancer en même temps que Camera3D.py (une seule application peut ouvrir la ZED).
"""
import os
os.environ["GLOG_minloglevel"] = "2"

import argparse
import csv
import math

import cv2
import numpy as np
import pyzed.sl as sl

# Zone de retrait : mêmes valeurs que Camera3D.py (à garder identiques)
SPHERE_CENTER_CAM = (0.0, 0.0, 0.55)
SPHERE_RADIUS_M = 0.30

# Le centre de la balle est derrière la surface vue : en moyenne ~2/3 du rayon (approximation)
CENTER_FACTOR = 2.0 / 3.0

WIN = "Balle rouge - ZED"


def cibles_guides():
    """Centre, 8 coins (+-0.14 m), 6 faces (+-0.20 m) de la sphère, en repère caméra (x droite, y haut, z avant)."""
    c = SPHERE_CENTER_CAM
    offs = [(0.0, 0.0, 0.0)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                offs.append((0.14 * sx, 0.14 * sy, 0.14 * sz))
    for ax in range(3):
        for s in (-1, 1):
            o = [0.0, 0.0, 0.0]
            o[ax] = 0.20 * s
            offs.append(tuple(o))
    return [(c[0] + o[0], c[1] + o[1], c[2] + o[2]) for o in offs]


def dans_sphere(p):
    d = np.array(p, dtype=float) - np.array(SPHERE_CENTER_CAM, dtype=float)
    return float(np.dot(d, d)) <= SPHERE_RADIUS_M ** 2


def zed_vers_repere_camera(p):
    """ZED (X droite, Y avant, Z haut) -> repère Camera3D (x droite, y haut, z avant)."""
    return (float(p[0]), float(p[2]), float(p[1]))


def ouvrir_zed():
    zed = sl.Camera()
    ip = sl.InitParameters()
    ip.camera_resolution = sl.RESOLUTION.HD720          # identique à Camera3D.py
    ip.depth_mode = sl.DEPTH_MODE.ULTRA
    ip.coordinate_units = sl.UNIT.METER
    ip.coordinate_system = sl.COORDINATE_SYSTEM.RIGHT_HANDED_Z_UP
    if zed.open(ip) != sl.ERROR_CODE.SUCCESS:
        print("Erreur : impossible d'ouvrir la ZED (Camera3D.py est-il encore lancé ?)")
        raise SystemExit(1)
    return zed


def acquerir(zed, rtime, image_zed, nuage):
    if zed.grab(rtime) != sl.ERROR_CODE.SUCCESS:
        return None
    zed.retrieve_image(image_zed, sl.VIEW.LEFT)
    zed.retrieve_measure(nuage, sl.MEASURE.XYZ)
    return image_zed.get_data()[:, :, :3].copy(), nuage.get_data()[:, :, :3]


def masque_rouge(img_bgr, smin, vmin):
    """Le rouge est à cheval sur la teinte 0/180 : deux plages."""
    hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
    m1 = cv2.inRange(hsv, np.array((0, smin, vmin), np.uint8), np.array((10, 255, 255), np.uint8))
    m2 = cv2.inRange(hsv, np.array((170, smin, vmin), np.uint8), np.array((179, 255, 255), np.uint8))
    m = cv2.bitwise_or(m1, m2)
    k = np.ones((5, 5), np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, k)
    return cv2.morphologyEx(m, cv2.MORPH_CLOSE, k)


def detecter_balle(img, xyz, args):
    """Retourne dict {pos (repère caméra), px, r_px} ou None. Filtre : forme ronde (le cube rouge est écarté)."""
    mask = masque_rouge(img, args.smin, args.vmin)
    cnts = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[-2]
    best, best_area = None, 0.0
    for c in cnts:
        a = cv2.contourArea(c)
        per = cv2.arcLength(c, True)
        if a < args.aire_min or per < 1e-6:
            continue
        if 4.0 * math.pi * a / (per * per) < args.rondeur:      # 1.0 = cercle parfait
            continue
        if a > best_area:
            best, best_area = c, a
    if best is None:
        return None
    blob = np.zeros(mask.shape, np.uint8)
    cv2.drawContours(blob, [best], -1, 255, -1)
    pts = xyz[blob > 0]
    pts = pts[np.isfinite(pts).all(axis=1)]
    if len(pts) < 30:
        return None
    med = np.median(pts, axis=0)
    proches = pts[np.linalg.norm(pts - med, axis=1) < 2.0 * args.rayon]     # rejette fond / bords
    if len(proches) < 30:
        return None
    surf = proches.mean(axis=0)
    n = float(np.linalg.norm(surf))
    if n < 1e-6:
        return None
    centre = surf + (CENTER_FACTOR * args.rayon) * surf / n                 # recule le long du rayon
    (u, v), r = cv2.minEnclosingCircle(best)
    return {"pos": zed_vers_repere_camera(centre), "px": (int(u), int(v)), "r_px": int(r)}


def texte(img, s, org, couleur=(0, 255, 0), echelle=0.7):
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_SIMPLEX, echelle, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_SIMPLEX, echelle, couleur, 2, cv2.LINE_AA)


def capturer(zed, rtime, image_zed, nuage, args):
    """Moyenne N images. Retourne (position, ecart_type_mm) ou (None, message)."""
    mesures = []
    for i in range(args.echantillons):
        fr = acquerir(zed, rtime, image_zed, nuage)
        if fr is None:
            continue
        d = detecter_balle(fr[0], fr[1], args)
        if d is not None:
            mesures.append(d["pos"])
        aff = fr[0].copy()
        texte(aff, "CAPTURE {}/{}".format(i + 1, args.echantillons), (30, 40), (0, 255, 255))
        cv2.imshow(WIN, aff)
        cv2.waitKey(1)
    if len(mesures) < 0.9 * args.echantillons:
        return None, "balle pas assez souvent détectée ({}/{})".format(len(mesures), args.echantillons)
    m = np.array(mesures)
    ecart = float(np.max(np.std(m, axis=0)) * 1000.0)
    if ecart > args.ecart_max_mm:
        return None, "mesure instable (écart-type {:.1f} mm > {:.1f}) : bras bien immobile ?".format(ecart, args.ecart_max_mm)
    pos = m.mean(axis=0)
    if not dans_sphere(pos):
        return None, "balle hors de la zone de retrait (sphère) : inutile pour la calibration"
    return pos, ecart


def main():
    ap = argparse.ArgumentParser(description="Détection de la balle rouge avec la ZED 2")
    ap.add_argument("--rayon", type=float, required=True, help="rayon de la balle en mètres (mesuré), ex. 0.02")
    ap.add_argument("--smin", type=int, default=120, help="saturation minimale du rouge (baisser si éclairage faible)")
    ap.add_argument("--vmin", type=int, default=70, help="luminosité minimale du rouge")
    ap.add_argument("--aire-min", type=float, default=80.0, dest="aire_min")
    ap.add_argument("--rondeur", type=float, default=0.7, help="0..1, filtre les formes non rondes")
    ap.add_argument("--echantillons", type=int, default=30)
    ap.add_argument("--ecart-max-mm", type=float, default=3.0, dest="ecart_max_mm")
    ap.add_argument("--sortie", default="points_camera.csv")
    args = ap.parse_args()

    zed = ouvrir_zed()
    rtime = sl.RuntimeParameters()
    image_zed, nuage = sl.Mat(), sl.Mat()
    cibles = cibles_guides()
    ti, numero, afficher_masque = 0, 1, False
    message = "Bras immobile, balle visible, puis ESPACE"
    nouveau = not os.path.exists(args.sortie)
    print("ESPACE=enregistrer  N/B=cible suivante/précédente  M=masque  Q=quitter")
    try:
        while True:
            fr = acquerir(zed, rtime, image_zed, nuage)
            if fr is None:
                continue
            img, xyz = fr
            d = detecter_balle(img, xyz, args)
            aff = img.copy()
            cible = cibles[ti] if ti < len(cibles) else None
            texte(aff, "point n{}   cible guide {}/{}".format(numero, min(ti + 1, len(cibles)), len(cibles)),
                  (20, 30), (255, 255, 0))
            if cible is not None:
                texte(aff, "cible cam: x={:.2f} y={:.2f} z={:.2f}".format(*cible), (20, 60), (255, 255, 0))
            if d is not None:
                p = d["pos"]
                ins = dans_sphere(p)
                col = (255, 0, 0) if ins else (0, 0, 255)
                cv2.circle(aff, d["px"], max(d["r_px"], 5), col, 2)
                texte(aff, "x={:.3f} y={:.3f} z={:.3f} {}".format(p[0], p[1], p[2], "IN" if ins else "OUT"), (20, 90), col)
                if cible is not None:
                    dd = np.array(cible) - np.array(p)
                    texte(aff, "reste: dx={:+.2f} dy={:+.2f} dz={:+.2f}".format(*dd), (20, 120), (0, 255, 255))
            else:
                texte(aff, "balle non detectee", (20, 90), (0, 0, 255))
            texte(aff, message, (20, aff.shape[0] - 20), (255, 255, 255), 0.6)
            cv2.imshow(WIN, aff)
            if afficher_masque:
                cv2.imshow("masque rouge", cv2.resize(masque_rouge(img, args.smin, args.vmin), None, fx=0.4, fy=0.4))
            k = cv2.waitKey(1) & 0xFF
            if k == ord('q'):
                break
            elif k == ord('m'):
                afficher_masque = not afficher_masque
                if not afficher_masque:
                    cv2.destroyWindow("masque rouge")
            elif k == ord('n'):
                ti = min(ti + 1, len(cibles))
            elif k == ord('b'):
                ti = max(ti - 1, 0)
            elif k == 32:
                pos, info = capturer(zed, rtime, image_zed, nuage, args)
                if pos is None:
                    message = "ECHEC : {}".format(info)
                    print(message)
                else:
                    message = "OK point {} enregistré".format(numero)
                    print("Point {} | Position balle : x={:.4f} y={:.4f} z={:.4f} (écart-type {:.1f} mm)".format(
                        numero, pos[0], pos[1], pos[2], info))
                    # ligne prête à recopier dans le tableau (3 dernières colonnes de POINTS)
                    print("A NOTER (caméra) : {:.4f}, {:.4f}, {:.4f}".format(pos[0], pos[1], pos[2]))
                    with open(args.sortie, "a", newline="") as f:
                        w = csv.writer(f)
                        if nouveau:
                            w.writerow(["id", "cam_x", "cam_y", "cam_z", "ecart_type_mm"])
                            nouveau = False
                        w.writerow([numero, "{:.4f}".format(pos[0]), "{:.4f}".format(pos[1]),
                                    "{:.4f}".format(pos[2]), "{:.1f}".format(info)])
                    numero += 1
                    ti = min(ti + 1, len(cibles))
    finally:
        zed.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()

"""
OV9281-kameran kalibrointi shakkilaudalla (OpenCV).

Käyttö:
    python calibrate_ov9281.py --square 25.0
    python calibrate_ov9281.py --square 25.0 --camera 1 --fisheye

Näppäimet:
    VÄLILYÖNTI  tallenna kuva (vain kun kulmat löytyvät, kehys vihreä)
    C           laske kalibrointi tallennetuista kuvista
    Q           lopeta

Tulokset menevät kansioon calibration/:
    calibration/images/*.png       kalibrointikuvat
    calibration/ov9281_calib.yaml  kameramatriisi, vääristymäkertoimet, RMS
"""

import argparse
import os
import time

import cv2
import numpy as np


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--camera", type=int, default=0, help="kameran indeksi (0, 1, ...)")
    p.add_argument("--cols", type=int, default=9, help="sisäkulmia vaakasuunnassa")
    p.add_argument("--rows", type=int, default=6, help="sisäkulmia pystysuunnassa")
    p.add_argument("--square", type=float, required=True, help="ruudun sivu millimetreinä, mitattuna tulosteesta")
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=800)
    p.add_argument("--fps", type=int, default=120)
    p.add_argument("--exposure", type=float, default=None,
                   help="manuaalivalotus (DirectShow: log2-sekunteina, esim. -7 = n. 8 ms)")
    p.add_argument("--backend", choices=["msmf", "dshow"], default="msmf",
                   help="Windowsin kamerarajapinta: msmf antaa 120 fps, dshow vain 10 fps")
    p.add_argument("--fisheye", action="store_true",
                   help="käytä kalansilmämallia, jos objektiivin kuvakulma on hyvin laaja")
    p.add_argument("--out", default="calibration")
    p.add_argument("--from-images", action="store_true",
                   help="laske kalibrointi jo tallennetuista kuvista ilman kameraa")
    return p.parse_args()


def open_camera(args):
    # MSMF antaa OV9281:stä 120 fps; DirectShow pakottaa YUY2:n ja jää 10 fps:iin
    backend = cv2.CAP_MSMF if args.backend == "msmf" else cv2.CAP_DSHOW
    cap = cv2.VideoCapture(args.camera, backend)
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, args.width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, args.height)
    cap.set(cv2.CAP_PROP_FPS, args.fps)
    if args.exposure is not None:
        cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25)  # DirectShow: 0.25 = manuaali
        cap.set(cv2.CAP_PROP_EXPOSURE, args.exposure)
    if not cap.isOpened():
        raise SystemExit(f"Kameraa {args.camera} ei saatu auki. Kokeile --camera 1.")
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    print(f"Kamera auki: {w}x{h}, pyydetty {args.fps} fps")
    return cap


def to_gray(frame):
    # OV9281 on mustavalkoinen, mutta MJPG tulee usein kolmikanavaisena
    return frame if frame.ndim == 2 else cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)


def find_corners_preview(gray, pattern, scale=0.5):
    """Nopea tunnistus pienennetystä kuvasta livenäkymää varten."""
    small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    flags = cv2.CALIB_CB_ADAPTIVE_THRESH | cv2.CALIB_CB_NORMALIZE_IMAGE | cv2.CALIB_CB_FAST_CHECK
    ok, corners = cv2.findChessboardCorners(small, pattern, flags)
    if ok:
        corners = corners / scale
    return ok, corners


def find_corners(gray, pattern):
    """Tarkka tunnistus täydestä kuvasta, ajetaan vain tallennettaessa."""
    flags = cv2.CALIB_CB_EXHAUSTIVE | cv2.CALIB_CB_ACCURACY | cv2.CALIB_CB_NORMALIZE_IMAGE
    ok, corners = cv2.findChessboardCornersSB(gray, pattern, flags)
    if ok:
        return ok, corners
    # Jos SB-tunnistus ei löydä kulmia, kokeillaan klassista tunnistusta ja tarkennetaan subpikseleihin
    flags = cv2.CALIB_CB_ADAPTIVE_THRESH | cv2.CALIB_CB_NORMALIZE_IMAGE
    ok, corners = cv2.findChessboardCorners(gray, pattern, flags)
    if ok:
        corners = cv2.cornerSubPix(gray, corners, (11, 11), (-1, -1),
                                   (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 50, 1e-3))
    return ok, corners


def calibrate(obj_pts, img_pts, image_size, fisheye):
    if fisheye:
        K = np.zeros((3, 3))
        D = np.zeros((4, 1))
        obj = [o.reshape(-1, 1, 3).astype(np.float64) for o in obj_pts]
        img = [i.reshape(-1, 1, 2).astype(np.float64) for i in img_pts]
        flags = (cv2.fisheye.CALIB_RECOMPUTE_EXTRINSIC
                 | cv2.fisheye.CALIB_CHECK_COND
                 | cv2.fisheye.CALIB_FIX_SKEW)
        rms, K, D, rvecs, tvecs = cv2.fisheye.calibrate(
            obj, img, image_size, K, D, flags=flags,
            criteria=(cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 100, 1e-6))
        return rms, K, D, None
    rms, K, D, rvecs, tvecs = cv2.calibrateCamera(obj_pts, img_pts, image_size, None, None)
    # Kuvakohtainen virhe paljastaa huonot kuvat
    per_view = []
    for o, i, r, t in zip(obj_pts, img_pts, rvecs, tvecs):
        proj, _ = cv2.projectPoints(o, r, t, K, D)
        per_view.append(float(np.sqrt(np.mean(np.sum((proj - i) ** 2, axis=2)))))
    return rms, K, D, per_view


def save(path, rms, K, D, image_size, args, n_images):
    fs = cv2.FileStorage(path, cv2.FILE_STORAGE_WRITE)
    fs.write("model", "fisheye" if args.fisheye else "pinhole")
    fs.write("image_width", image_size[0])
    fs.write("image_height", image_size[1])
    fs.write("board_cols", args.cols)
    fs.write("board_rows", args.rows)
    fs.write("square_mm", args.square)
    fs.write("n_images", n_images)
    fs.write("rms_px", rms)
    fs.write("camera_matrix", K)
    fs.write("dist_coeffs", D)
    fs.write("date", time.strftime("%Y-%m-%d %H:%M"))
    fs.release()


def run_and_report(obj_pts, img_pts, image_size, args, names):
    rms, K, D, per_view = calibrate(obj_pts, img_pts, image_size, args.fisheye)
    out = os.path.join(args.out, "ov9281_calib.yaml")
    save(out, rms, K, D, image_size, args, len(img_pts))
    print(f"\nKuvakoko: {image_size[0]}x{image_size[1]}, kuvia: {len(img_pts)}")
    print(f"Reprojektiovirhe (RMS): {rms:.3f} px")
    print("Kameramatriisi:\n", K)
    print("Vääristymäkertoimet:", D.ravel())
    if per_view:
        worst = sorted(zip(names, per_view), key=lambda x: -x[1])[:3]
        print("Huonoimmat kuvat:", ", ".join(f"{n} ({e:.2f} px)" for n, e in worst))
    print(f"Tallennettu: {out}\n")


def next_index(img_dir):
    nums = [int(f[6:8]) for f in os.listdir(img_dir)
            if f.startswith("calib_") and f.endswith(".png") and f[6:8].isdigit()]
    return max(nums) + 1 if nums else 0


def main():
    args = parse_args()
    pattern = (args.cols, args.rows)
    img_dir = os.path.join(args.out, "images")
    os.makedirs(img_dir, exist_ok=True)

    objp = np.zeros((args.cols * args.rows, 3), np.float32)
    objp[:, :2] = np.mgrid[0:args.cols, 0:args.rows].T.reshape(-1, 2) * args.square

    if args.from_images:
        files = sorted(f for f in os.listdir(img_dir) if f.endswith(".png"))
        obj_pts, img_pts, names, image_size = [], [], [], None
        for f in files:
            gray = cv2.imread(os.path.join(img_dir, f), cv2.IMREAD_GRAYSCALE)
            ok, corners = find_corners(gray, pattern)
            if not ok:
                print(f"{f}: kulmia ei löytynyt, ohitetaan")
                continue
            image_size = gray.shape[::-1]
            obj_pts.append(objp.copy())
            img_pts.append(corners)
            names.append(os.path.splitext(f)[0])
        if len(img_pts) < 10:
            raise SystemExit(f"Liian vähän käyttökelpoisia kuvia ({len(img_pts)}).")
        run_and_report(obj_pts, img_pts, image_size, args, names)
        return

    obj_pts, img_pts, names, image_size = [], [], [], None
    cap = open_camera(args)
    last_t, fps = time.time(), 0.0

    while True:
        ok, frame = cap.read()
        if not ok:
            print("Kuvan luku epäonnistui")
            break
        gray = to_gray(frame)
        image_size = gray.shape[::-1]

        now = time.time()
        fps = 0.9 * fps + 0.1 * (1.0 / max(now - last_t, 1e-6))
        last_t = now

        found, corners = find_corners_preview(gray, pattern)
        view = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
        if found:
            cv2.drawChessboardCorners(view, pattern, corners, found)
        color = (0, 200, 0) if found else (0, 0, 220)
        cv2.rectangle(view, (0, 0), (view.shape[1] - 1, view.shape[0] - 1), color, 6)
        cv2.putText(view, f"kuvia: {len(img_pts)}   {fps:5.1f} fps   [SPACE] tallenna  [C] kalibroi  [Q] lopeta",
                    (12, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
        cv2.imshow("OV9281 kalibrointi", view)

        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), ord("Q")):
            break
        if key == ord(" ") and found:
            found, corners = find_corners(gray, pattern)
            if not found:
                print("Tarkka tunnistus ei löytänyt kulmia, yritä uudelleen")
                continue
            idx = next_index(img_dir)  # ei koskaan ylikirjoita vanhoja kuvia
            name = f"calib_{idx:02d}"
            cv2.imwrite(os.path.join(img_dir, name + ".png"), gray)
            obj_pts.append(objp.copy())
            img_pts.append(corners)
            names.append(name)
            print(f"Tallennettu {name}")
        if key in (ord("c"), ord("C")):
            if len(img_pts) < 10:
                print(f"Kuvia on vasta {len(img_pts)}. Ota ainakin 15, laskenta alkaa 10 kuvasta.")
                continue
            busy = view.copy()
            cv2.putText(busy, "Lasketaan kalibrointia... katso tulos komentoikkunasta",
                        (12, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 200, 255), 2)
            cv2.imshow("OV9281 kalibrointi", busy)
            cv2.waitKey(1)
            print(f"\nLasketaan kalibrointia {len(img_pts)} kuvasta...")
            run_and_report(obj_pts, img_pts, image_size, args, names)

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()

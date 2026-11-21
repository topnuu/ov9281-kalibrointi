"""
OV9281:n kuvanopeustesti.

Kokeilee eri yhdistelmiä (Windowsin kamerarajapinta, kuvaformaatti, resoluutio)
ja mittaa, montako kuvaa sekunnissa kamera oikeasti antaa. Kuvaa ei näytetä
eikä käsitellä, joten tulos kertoo kameran ja USB:n nopeuden, ei Pythonin.

Käyttö:
    python fps_test.py
    python fps_test.py --camera 1
    python fps_test.py --exposure -7
"""

import argparse
import time

import cv2

RESOLUTIONS = [(1280, 800), (1280, 720), (640, 400), (640, 480), (320, 240)]
FORMATS = ["MJPG", "YUY2", "GREY"]
BACKENDS = [("DSHOW", cv2.CAP_DSHOW), ("MSMF", cv2.CAP_MSMF)]


def fourcc_str(value):
    v = int(value)
    s = "".join(chr((v >> 8 * i) & 0xFF) for i in range(4))
    return s if s.isprintable() and s.strip() else f"0x{v:08x}"


def measure(camera, backend, fmt, w, h, exposure, n_frames=150, warmup=20):
    cap = cv2.VideoCapture(camera, backend)
    if not cap.isOpened():
        return None
    try:
        # Järjestyksellä on väliä: formaatti ensin, sitten koko ja nopeus
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*fmt))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
        cap.set(cv2.CAP_PROP_FPS, 120)
        if exposure is not None:
            cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25)
            cap.set(cv2.CAP_PROP_EXPOSURE, exposure)

        got_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        got_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        got_fmt = fourcc_str(cap.get(cv2.CAP_PROP_FOURCC))
        claimed = cap.get(cv2.CAP_PROP_FPS)

        for _ in range(warmup):
            if not cap.read()[0]:
                return {"error": "kuvaa ei saatu"}

        t0 = time.perf_counter()
        ok_frames = 0
        for _ in range(n_frames):
            ok, _ = cap.read()
            if ok:
                ok_frames += 1
        dt = time.perf_counter() - t0
        return {
            "size": f"{got_w}x{got_h}",
            "fmt": got_fmt,
            "claimed": claimed,
            "fps": ok_frames / dt if dt > 0 else 0.0,
        }
    finally:
        cap.release()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--camera", type=int, default=0)
    p.add_argument("--exposure", type=float, default=-7,
                   help="kiinteä valotus, jotta automaattivalotus ei hidasta (oletus -7)")
    args = p.parse_args()

    print(f"Kamera {args.camera}, valotus {args.exposure}\n")
    header = f"{'rajapinta':<8} {'pyydetty':<16} {'saatu koko':<11} {'saatu fmt':<10} {'ilmoitettu':>10} {'MITATTU fps':>12}"
    print(header)
    print("-" * len(header))

    results = []
    for bname, backend in BACKENDS:
        for fmt in FORMATS:
            for w, h in RESOLUTIONS:
                r = measure(args.camera, backend, fmt, w, h, args.exposure)
                req = f"{fmt} {w}x{h}"
                if r is None:
                    print(f"{bname:<8} {req:<16} kamera ei auennut")
                    continue
                if "error" in r:
                    print(f"{bname:<8} {req:<16} {r['error']}")
                    continue
                print(f"{bname:<8} {req:<16} {r['size']:<11} {r['fmt']:<10} "
                      f"{r['claimed']:>10.1f} {r['fps']:>12.1f}")
                results.append((r["fps"], bname, req, r["size"], r["fmt"]))

    if results:
        results.sort(reverse=True)
        print("\nNopeimmat:")
        for fps, bname, req, size, fmt in results[:5]:
            print(f"  {fps:6.1f} fps  {bname}  pyydetty {req}  ->  saatu {size} {fmt}")


if __name__ == "__main__":
    main()

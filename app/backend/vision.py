"""Hand position tracking (wrists) on a Hailo-8L. Waits quietly until a camera and chip exist."""
import threading, time

HEF = "/usr/share/hailo-models/yolov8s_pose_h8l_pi.hef"
state = {"camera": False, "hands": [], "error": "starting"}

def _run():
    from picamera2 import Picamera2
    from picamera2.devices import Hailo
    from pose_estimation_utils import PoseEstPostProcessing
    with Hailo(HEF, output_type="FLOAT32") as hailo:
        h, w, _ = hailo.get_input_shape()
        post = PoseEstPostProcessing(20, 0.5, 0.7, 15, [8, 16, 32])
        while not Picamera2.global_camera_info():
            state["error"] = "no camera"
            time.sleep(5)
        with Picamera2() as cam:
            cam.configure(cam.create_preview_configuration({"size": (w, h), "format": "RGB888"}))
            cam.start()
            state.update(camera=True, error="")
            while True:
                frame = cam.capture_array()[:, :, ::-1].copy()   # BGR to RGB
                raw = {k: v[None] for k, v in hailo.run(frame).items()}
                r = post.post_process(raw, h, w, 1)
                hands = []
                for score, points, seen in zip(r["scores"][0], r["keypoints"][0], r["joint_scores"][0]):
                    if score[0] < 0.5:
                        continue
                    for i, side in ((9, "left"), (10, "right")):
                        if seen[i][0] > 0.5:
                            hands.append({"hand": side, "x": round(float(points[i][0]) / w, 2),
                                          "y": round(float(points[i][1]) / h, 2)})
                state["hands"] = hands
                time.sleep(0.03)

def _keep_running():
    while True:
        try:
            _run()
        except ImportError:
            state["error"] = "camera AI only works on the Pi"
            return
        except Exception as e:
            state.update(camera=False, hands=[], error=str(e)[:100])
            time.sleep(10)

def start():
    threading.Thread(target=_keep_running, daemon=True).start()

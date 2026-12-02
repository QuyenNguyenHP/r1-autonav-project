"""MediaPipe dependency is optional for tests and isolated from other ROS nodes."""
class MediaPipeBackend:
    def __init__(self,model_path,num_hands,threshold):
        import mediapipe as mp
        self.mp=mp
        self.engine=mp.tasks.vision.GestureRecognizer.create_from_options(
            mp.tasks.vision.GestureRecognizerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(model_path)),
                running_mode=mp.tasks.vision.RunningMode.VIDEO,
                num_hands=num_hands,
                canned_gestures_classifier_options=mp.tasks.components.processors.ClassifierOptions(score_threshold=threshold)))
    def recognize(self,rgb,timestamp_ms):
        return self.engine.recognize_for_video(self.mp.Image(image_format=self.mp.ImageFormat.SRGB,data=rgb),timestamp_ms)
    def close(self): self.engine.close()

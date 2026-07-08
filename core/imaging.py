import cv2


def letterbox(frame, target_w, target_h):
    fh, fw = frame.shape[:2]
    if fw == 0 or fh == 0 or target_w < 1 or target_h < 1:
        return frame
    scale = min(target_w / fw, target_h / fh)
    new_w = max(1, min(target_w, round(fw * scale)))
    new_h = max(1, min(target_h, round(fh * scale)))
    interp = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR
    resized = cv2.resize(frame, (new_w, new_h), interpolation=interp)
    top = (target_h - new_h) // 2
    bottom = target_h - new_h - top
    left = (target_w - new_w) // 2
    right = target_w - new_w - left
    if top or bottom or left or right:
        resized = cv2.copyMakeBorder(resized, top, bottom, left, right, cv2.BORDER_CONSTANT, value=(0, 0, 0))
    return resized

"""On-demand X11 snapshots from the verified lesson's private VTE display."""
import sys


def main():
    import gi
    gi.require_version('Gdk', '3.0')
    from gi.repository import Gdk, GdkPixbuf

    scale = int(sys.argv[1])
    rect = tuple(2 * int(v) for v in sys.argv[2:])
    if len(rect) != 4 or rect[2] * 9 != rect[3] * 16:
        raise ValueError("Terminal capture must match the output aspect ratio")
    root = Gdk.get_default_root_window()
    while sys.stdin.buffer.read(1):
        pixels = Gdk.pixbuf_get_from_window(root, *rect)
        if pixels is None:
            raise RuntimeError("Could not read the terminal window")
        frame = pixels.scale_simple(1920*scale, 1080*scale, GdkPixbuf.InterpType.BILINEAR)
        ok, data = frame.save_to_bufferv("jpeg", ["quality"], ["95"])
        if not ok:
            raise RuntimeError("Could not encode the terminal frame")
        sys.stdout.buffer.write(len(data).to_bytes(4, "big") + data)
        sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()

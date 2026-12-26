"""Native GTK/VTE window on the recorder's private X display."""
import math
import os
import sys
import gi
import cairo
gi.require_version('Gtk','3.0')
gi.require_version('Vte','2.91')
from gi.repository import Gtk, Gdk, GLib, Vte, Pango

shell, log, environment, *crop = sys.argv[1:]
# Keep the title bar and character cells at native size. Extend the body
# for a widescreen lesson instead of stretching a shorter window in post.
top, height = 58, 914
if crop:
    left, y, width, h = map(int, crop)
    top, height = y - 2, h + 4
ubuntu = environment == "ubuntu"
background = os.getenv('SHOWFLOW_TERMINAL_COLOR') or ('#300a24' if ubuntu else '#1e1e1e')
transparency = float(os.getenv('SHOWFLOW_TERMINAL_TRANSPARENCY', '0'))
wall = os.getenv('SHOWFLOW_TERMINAL_WALL')
def linear(channel):
    v = int(channel,16)/255
    return v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4

light = sum(w*linear(background[i:i+2]) for w,i in zip((.2126,.7152,.0722),(1,3,5))) > .179
radius = 14 if ubuntu else 26
window = Gtk.Window()
window.set_decorated(False)
window.set_default_size(4096,2160)
window.move(0,0)
fixed = Gtk.Fixed()
window.add(fixed)

def color(value):
    result = Gdk.RGBA()
    result.parse(value)
    return result

def paint(_, cr):
    cr.scale(2,2)
    def fill(value):
        rgb = color(value)
        cr.set_source_rgb(rgb.red,rgb.green,rgb.blue)
    def rounded(x,y,w,h,r):
        cr.new_sub_path()
        for i, (a,b) in enumerate([(x+w-r,y+r),(x+w-r,y+h-r),(x+r,y+h-r),(x+r,y+r)]):
            cr.arc(a,b,r,(i-1)*math.pi/2,i*math.pi/2)
        cr.close_path()
    if wall:
        cr.set_source_surface(cairo.ImageSurface.create_from_png(wall))
        cr.get_source().set_extend(cairo.EXTEND_PAD)
    elif ubuntu:
        gradient = cairo.LinearGradient(0,0,2048,1080)
        gradient.add_color_stop_rgb(0, .20, .05, .24)
        gradient.add_color_stop_rgb(.56, .49, .085, .26)
        gradient.add_color_stop_rgb(1, .91, .29, .16)
        cr.set_source(gradient)
    else:
        fill('#000000')
    cr.paint()
    cr.translate(0, top - 58)
    rounded(86,58,1876,height,radius)
    tint = color(background)
    cr.set_source_rgba(tint.red,tint.green,tint.blue,1-transparency)
    cr.fill_preserve()
    cr.save()
    cr.clip()
    fill('#303030' if ubuntu else '#202029')
    cr.rectangle(86,58,1876,48)
    cr.fill()
    cr.restore()
    if ubuntu:
        rounded(86,58,1876,height,radius)
        fill('#55555a')
        cr.set_line_width(1.5)
        cr.stroke()
    else:
        # Outer keyline and inset reflection follow the same corner centers.
        rounded(85.5,57.5,1877,height+1,radius+.5)
        cr.set_source_rgba(0,0,0,.46)
        cr.set_line_width(1)
        cr.stroke()
        rounded(86.75,58.75,1874.5,height-1.5,radius-.75)
        highlight = cairo.LinearGradient(0,58,0,972)
        highlight.add_color_stop_rgba(0,1,1,1,.26)
        highlight.add_color_stop_rgba(.14,1,1,1,.19)
        highlight.add_color_stop_rgba(1,1,1,1,.16)
        cr.set_source(highlight)
        cr.set_line_width(1.5)
        cr.stroke()
    if ubuntu:
        fill('#f4f4f4')
        cr.select_font_face('Ubuntu Sans', 0, 1)
        cr.set_font_size(20)
        title = 'demo@ubuntu: ~'
        cr.move_to(1024-cr.text_extents(title).width/2,89)
        cr.show_text(title)
        cr.set_line_width(2.2)
        # New tab, search, menu and right-aligned window controls.
        rounded(102,66,40,32,6)
        cr.set_source_rgb(.32,.32,.32)
        cr.stroke()
        fill('#eeeeee')
        cr.move_to(115,82); cr.line_to(129,82)
        cr.move_to(122,75); cr.line_to(122,89)
        cr.stroke()
        cr.arc(1732,80,6,0,2*math.pi)
        cr.stroke()
        cr.move_to(1737,85); cr.line_to(1742,90)
        for y in (76,82,88):
            cr.move_to(1773,y); cr.line_to(1790,y)
        cr.stroke()
        for x in (1840,1885,1930):
            fill('#454545')
            cr.arc(x,82,14,0,2*math.pi)
            cr.fill()
        fill('#fafafa')
        cr.set_line_width(1.8)
        cr.move_to(1835,85); cr.line_to(1845,85)
        cr.rectangle(1880,77,10,10)
        for z in (-5,5):
            cr.move_to(1925,82+z); cr.line_to(1935,82-z)
        cr.stroke()
        return
    for i, tone in enumerate(['#ff5f57','#febc2e','#28c840']):
        fill(tone)
        cr.arc(110+35*i,82,10.5,0,2*math.pi)
        cr.fill()
    fill('#55b9ec')
    rounded(212,72,10,6,2)
    cr.fill()
    rounded(212,75,22,15,2)
    cr.fill()
    fill('#98deff')
    cr.rectangle(213,76,20,2)
    cr.fill()
    fill('#a2a2ac')
    cr.select_font_face('DejaVu Sans',0,1)
    cr.set_font_size(19)
    cr.move_to(242,90)
    cr.show_text(f"demo — -{shell} — {term.get_column_count()}×{term.get_row_count()}")
    return False

term = Vte.Terminal()
term.set_font(Pango.FontDescription.from_string("DejaVu Sans Mono 55px"))
term.set_color_background(color(background))
if not light:
    # Keep ANSI blue (including Streamlit startup messages) legible on charcoal.
    palette = "1e1e1e ff6961 60d394 ffd866 70acff d497ff 66d9ef e5e5e5 909090 ff8580 8fe594 ffe595 94c4ff e4b8ff 99eaff ffffff"
    term.set_colors(color('#f5f5f5'), color(background), [color('#'+rgb) for rgb in palette.split()])
if transparency:
    # Let the already blended GTK image show through between glyphs.
    term.set_clear_background(False)
term.set_color_foreground(color('#101010' if light else '#f5f5f5'))
term.set_color_cursor(color('#343434' if light else '#a4a4a4'))
term.set_cursor_blink_mode(Vte.CursorBlinkMode.OFF)
term.set_cursor_shape(Vte.CursorShape.BLOCK)
term.set_cell_height_scale(1.09)
rows = (2 * (height - 68)) // term.get_char_height() if crop else 24
term.set_size(110,rows)
term.set_size_request(term.get_char_width()*110 + 2,term.get_char_height()*rows + 2)
image = cairo.ImageSurface(cairo.FORMAT_RGB24,4096,2160)
paint(None,cairo.Context(image))
image.write_to_png(log+'.png')
fixed.put(Gtk.Image.new_from_file(log+'.png'),0,0)
fixed.put(term,202,2*(top+56))
window.show_all()
window.get_window().focus(Gdk.CURRENT_TIME)
term.grab_focus()
window.get_window().set_cursor(Gdk.Cursor.new_for_display(window.get_display(),Gdk.CursorType.BLANK_CURSOR))
term.get_window().set_cursor(Gdk.Cursor.new_for_display(window.get_display(),Gdk.CursorType.BLANK_CURSOR))
command = "/usr/bin/zsh -d" if shell == "zsh" else "env PS1='demo@studio ~ $ ' /bin/bash --noprofile --norc"
if ubuntu and shell == 'bash':
    command = r"env PS1='\[\e[01;32m\]demo@ubuntu\[\e[00m\]:\[\e[01;34m\]~\[\e[00m\]$ ' /bin/bash --noprofile --norc"
term.spawn_async(Vte.PtyFlags.DEFAULT, os.getcwd(), ['/usr/bin/script','-qefc',command,log],
                None, GLib.SpawnFlags.DEFAULT, None,None,-1,None,None,None)
def feed(fd, condition):
    data = os.read(fd,4096)
    if not data:
        Gtk.main_quit()
        return False
    term.feed_child(data)
    return True

GLib.io_add_watch(0,GLib.IO_IN|GLib.IO_HUP,feed)
term.connect("child-exited", lambda _,code: Gtk.main_quit())

Gtk.main()

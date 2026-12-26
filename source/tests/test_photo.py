"""The background photo."""
import json, time
import pytest
from PyQt6.QtGui import QColor, QImage
import photo, project


def picture(path, color, w=400, h=300): i = QImage(w, h, QImage.Format.Format_RGB32); i.fill(QColor(color)); i.setText("Secret", "home address"); assert i.save(str(path)); return str(path)


def test_copy(tmp_path, monkeypatch, qapp):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "d é")); a = photo.use(picture(tmp_path / "a.png", "red")); f = photo.folder() / a; assert f.stat().st_mode & 0o77 == 0 and b"home address" not in f.read_bytes()
    big = photo.use(picture(tmp_path / "wrong name.txt.jpg", "blue", 6000, 1500)); i = QImage(str(photo.folder() / big)); assert [i.width(), i.height()] == [3840, 960] and [x.name for x in photo.folder().iterdir()] == [big]       # only the newest is kept
    for bad in (__file__, "/nowhere.png", str(tmp_path)):
        with pytest.raises(project.Problem): photo.use(bad)
    assert (photo.folder() / big).exists() and (tmp_path / "a.png").exists(); photo.drop(); assert not list(photo.folder().iterdir())


def test_in_the_window(ui):
    p = picture(ui.home / "my #1 'photo'.png", "#ff0000"); at = lambda: (lambda i: i.pixelColor(i.width() // 2, i.height() - 60))(ui.win.grab().toImage())
    def becomes(ok):
        end = time.time() + 6
        while not ok(at()) and time.time() < end: ui.js("return 1"); time.sleep(.03)
        assert ok(at()), at().getRgb()
    becomes(lambda c: c.red() < 10); ui.js("openSettings('look')"); assert not ui.js("return $('setrows').textContent.includes('How strongly')"); ui.win.bridge.photoPicked.emit(p); ui.until("opt('photo') && $('setrows').textContent.includes('How strongly')"); ui.js("closeSettings()")
    becomes(lambda c: 75 < c.red() < 105 and c.green() < 10); ui.js("put('photoShow',100)"); becomes(lambda c: c.red() > 245); ui.js("put('photoBlur',20)"); becomes(lambda c: c.red() > 245)
    ui.js("put('opacity',50); put('photoShow',5)"); becomes(lambda c: c.alpha() < 160); ui.js("put('opacity',100); put('photoShow',100); put('photoFit','contain')"); becomes(lambda c: c.red() > 245 or c.red() < 10); assert ui.do("echo works")[2] == "works"
    was = ui.js("return opt('photo')"); ui.win.bridge.photoPicked.emit(__file__); ui.until("photoNews.includes('photo')"); assert ui.js("return opt('photo')") == was                       # a bad file changes nothing
    assert json.loads((ui.home / "cfg/settings.json").read_text())["photo"] == was; ui.js("openSettings('look'); [...document.querySelectorAll('#setrows button')].find(b=>b.textContent==='Remove').click(); closeSettings()"); becomes(lambda c: c.red() < 10)


def test_choosing_one(ui):
    from PyQt6.QtWidgets import QFileDialog
    p = picture(ui.home / "x.png", "#00ff00"); ui.js("openSettings('look'); [...document.querySelectorAll('#setrows button')].find(b=>b.textContent.startsWith('Choose a photo')).click()"); find = lambda: ui.win.findChildren(QFileDialog); end = time.time() + 5
    while not find() and time.time() < end: ui.js("return 1"); time.sleep(.02)
    d = find()[0]; assert d.fileMode() == QFileDialog.FileMode.ExistingFile; d.fileSelected.emit(p); d.close(); ui.until("/^[0-9a-f]+[.]jpg$/.test(opt('photo'))")

# Bonsai - OpenBIM Blender Add-on
# Copyright (C) 2026
# SPDX-License-Identifier: GPL-3.0-or-later
# This file was generated with the assistance of an AI coding tool.

"""Turn a drawing SVG, or any part of it, into pixels using an installed browser.

Drawing stylesheets rely on patterns, markers, nested rules and font handling that only
browser engines implement completely, so nothing here interprets the SVG itself. This
module doesn't use Blender, so that it can run on worker threads and be tested alone.
"""

import html
import itertools
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import NamedTuple, Optional

import numpy as np
from PIL import Image

Rect = tuple[float, float, float, float]  # x, y, width, height in SVG user units, y down.

TIMEOUT = 60
MIN_WINDOW = 600  # Browsers refuse windows much smaller than this.
WINDOWS_BROWSERS = ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe")
MACOS_BROWSERS = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
)
PATH_BROWSERS = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge")
ROOT = re.compile(r"<svg\b(?:[^>\"']|\"[^\"]*\"|'[^']*')*>")
ATTRIBUTE = r"\s{}\s*=\s*(\"[^\"]*\"|'[^']*')"
IMAGE = re.compile(r"<image\b(?:[^>\"']|\"[^\"]*\"|'[^']*')*>")
HREF = re.compile(r"(\s(?:xlink:)?href\s*=\s*)(\"[^\"]*\"|'[^']*')")


def find_browser() -> Optional[str]:
    candidates = [
        os.path.join(os.environ[variable], browser)
        for variable in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA")
        if os.environ.get(variable)
        for browser in WINDOWS_BROWSERS
    ]
    for candidate in (*candidates, *MACOS_BROWSERS):
        if os.path.isfile(candidate):
            return candidate
    return next((path for name in PATH_BROWSERS if (path := shutil.which(name))), None)


class Page:
    """A drawing SVG that can be cropped by rewriting only its root element."""

    serials = itertools.count()

    def __init__(self, source: str, folder: Path):
        self.serial = next(self.serials)  # Later pages supersede earlier ones.
        root = ROOT.search(source)
        view_box = root and re.search(ATTRIBUTE.format("viewBox"), root[0])
        if not view_box:
            raise ValueError("Drawing SVG needs a viewBox")
        values = [float(v) for v in re.split(r"[\s,]+", view_box[1][1:-1].strip())]
        if len(values) != 4 or min(values[2:]) <= 0:
            raise ValueError("Drawing SVG needs a positive viewBox")
        self.view_box: Rect = tuple(values)
        self.root = root[0][len("<svg") :]
        for name in ("viewBox", "width", "height", "preserveAspectRatio"):
            self.root = re.sub(ATTRIBUTE.format(name), "", self.root)
        self.before = source[: root.start()]
        # The cropped copy is written elsewhere, so relative images such as underlays need full paths.
        self.after = IMAGE.sub(lambda m: HREF.sub(lambda h: self.absolute(h, folder), m[0]), source[root.end() :])

    @staticmethod
    def absolute(href: re.Match, folder: Path) -> str:
        target = html.unescape(href[2][1:-1])
        if not target or re.match(r"#|[A-Za-z][A-Za-z0-9+.-]+:", target):
            return href[0]
        return f'{href[1]}"{html.escape((folder / target).resolve().as_uri())}"'

    def crop(self, rect: Rect, size: tuple[int, int]) -> str:
        return (
            f'{self.before}<svg viewBox="{" ".join(map(repr, rect))}" width="{size[0]}px" height="{size[1]}px"'
            f' preserveAspectRatio="none"{self.root}{self.after}'
        )


class Render(NamedTuple):
    rect: Rect
    size: tuple[int, int]
    pixels: np.ndarray  # Flat RGBA floats, bottom row first, as Blender's GPU textures expect.


class Browser:
    """Renders one image at a time in a hidden browser, without blocking the caller."""

    def __init__(self, executable: str):
        self.executable = executable
        self.folder = Path(tempfile.mkdtemp(prefix="bonsai_svg_"))
        self.process: Optional[subprocess.Popen] = None
        self.thread: Optional[threading.Thread] = None
        self.closed = False
        self.result: Optional[Render] = None
        self.error: Optional[str] = None

    @property
    def is_busy(self) -> bool:
        return self.thread is not None and self.thread.is_alive()

    def start(self, page: Page, rect: Rect, size: tuple[int, int]) -> None:
        self.result = self.error = None
        self.thread = threading.Thread(target=self.run, args=(page, rect, size), daemon=True)
        self.thread.start()

    def run(self, page: Page, rect: Rect, size: tuple[int, int]) -> None:
        try:
            self.result = self.render(page, rect, size)
        except Exception as error:
            if not self.closed:
                self.error = f"{type(error).__name__}: {error}"

    def render(self, page: Page, rect: Rect, size: tuple[int, int]) -> Render:
        source, target = self.folder / "page.svg", self.folder / "page.png"
        target.unlink(missing_ok=True)
        window = tuple(max(v, MIN_WINDOW) for v in size)
        source.write_text(page.crop(rect, size), encoding="utf-8")
        frame = self.folder / "page.html"
        frame.write_text(
            '<!DOCTYPE html><body style="margin:0;background:white">'
            '<iframe sandbox="allow-same-origin" src="page.svg" style="display:block;border:0;width:{}px;height:{}px">'.format(
                *size
            )
        )
        self.process = subprocess.Popen(
            [
                self.executable,
                "--headless=new",
                "--disable-gpu",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-extensions",
                "--hide-scrollbars",
                "--force-device-scale-factor=1",
                # A drawing may come from anyone, so no network. The sandboxed frame blocks scripts.
                "--host-resolver-rules=MAP * ~NOTFOUND",
                f"--user-data-dir={self.folder / 'profile'}",
                f"--window-size={window[0]},{window[1]}",
                f"--screenshot={target}",
                frame.as_uri(),
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        try:
            if self.closed:
                raise RuntimeError("closed")
            self.process.wait(TIMEOUT)
        finally:
            if self.process.poll() is None:
                self.process.kill()
                self.process.wait()
        if not target.is_file():
            raise RuntimeError(f"no image was produced (exit code {self.process.returncode})")
        with Image.open(target) as image:
            if image.size != window:
                raise RuntimeError(f"expected a {window} image, got {image.size}")
            pixels = np.asarray(image.convert("RGBA").crop((0, 0, *size)))[::-1].astype(np.float32).ravel()
        pixels /= 255
        return Render(rect, tuple(size), pixels)

    def close(self) -> None:
        self.closed = True
        if self.is_busy:
            if self.process and self.process.poll() is None:
                self.process.kill()
            self.thread.join(2)
        for _ in range(10):  # The browser's other processes take a moment to let go of their files.
            shutil.rmtree(self.folder, ignore_errors=True)
            if not self.folder.exists():
                break
            time.sleep(0.05)

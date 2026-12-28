# Distribution notes

The MIT license covers Showflow's original code. Third-party assets and software retain their own terms.

- DejaVu fonts include Bitstream Vera glyphs, copyright 2003 Bitstream, Inc. See src/showflow/fonts/DejaVu-LICENSE.txt for redistribution terms.
- Inter Latin is distributed under the SIL Open Font License 1.1. See src/showflow/fonts/Inter-LICENSE.txt.
- Ubuntu Sans is copyright 2011, 2022, 2023 Canonical Ltd. and distributed under the Ubuntu Font Licence 1.0. See src/showflow/fonts/Ubuntu-LICENSE.txt.
- The 35 keyboard press and release samples in src/showflow/keyboard are distributed with permission from the recorder. The original source video is excluded.
- [Tabler Icons 3.61.0](https://github.com/tabler/tabler-icons/tree/v3.61.0), Copyright (c) 2020-2026 Paweł Kuna, MIT license. See src/showflow/dock_icons/Tabler-LICENSE.txt for the full notice. Showflow rasterizes the outline folder, compass, world, terminal-2, notes, list-check, apps and code symbols into PNGs and adds its own colors, backgrounds and shadows.
- Desktop backgrounds are generated in code by default. Local wallpaper and icon sheets are excluded from both distributions.
- The repository demo shows third-party interfaces for illustration. The Python distributions exclude the GIF and MP4. Product names, marks and interfaces belong to their owners.
- FFmpeg, Chromium and desktop applications are installed separately. Check the terms of your particular builds before redistributing them.
- Playwright, Pillow and Kokoro ONNX are installed as dependencies. The Kokoro stack uses GPL-licensed components including phonemizer and eSpeak NG. Check their obligations before bundling or redistributing a runtime.
- Kokoro model and voice data are separate downloads from https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0. Check the upstream terms before redistribution.
- Browser profiles use cryptography and keyring. Optional local recognition uses a separately installed Tesseract executable and English language data.

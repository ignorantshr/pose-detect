#!/bin/bash
set -e

APP_NAME="坐如弓"
SPEC="posture_detection.spec"
DIST="dist"
DMG_DIR="$DIST/dmg_staging"
DMG_OUT="$DIST/${APP_NAME}.dmg"

echo "==> Building .app with PyInstaller..."
uv run pyinstaller "$SPEC" --noconfirm

echo "==> Removing quarantine..."
xattr -cr "$DIST/${APP_NAME}.app"

echo "==> Preparing DMG staging..."
rm -rf "$DMG_DIR" "$DMG_OUT"
mkdir -p "$DMG_DIR"
cp -R "$DIST/${APP_NAME}.app" "$DMG_DIR/"
ln -s /Applications "$DMG_DIR/Applications"

echo "==> Creating DMG..."
hdiutil create -volname "$APP_NAME" \
    -srcfolder "$DMG_DIR" \
    -ov -format UDZO \
    "$DMG_OUT"

rm -rf "$DMG_DIR"

echo "==> Done: $DMG_OUT"
echo "    Size: $(du -h "$DMG_OUT" | cut -f1)"

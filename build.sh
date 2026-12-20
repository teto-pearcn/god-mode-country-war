#!/usr/bin/env bash
# 手工工具链打包 APK（不用 Gradle）：aapt2 + javac + d8 + zipalign + apksigner
#
# 前置条件：
#   JDK 17，并设置 JAVA_HOME
#   Android SDK（platform android-34、build-tools 34.x），并设置 ANDROID_HOME
#   python3（生成图标用）
#
# 可选环境变量：
#   BUILD_TOOLS   build-tools 目录（默认 $ANDROID_HOME/build-tools/34.0.0）
#   PLATFORM      平台目录（默认 $ANDROID_HOME/platforms/android-34）
#   KEYSTORE      签名密钥库路径（默认 ./debug.keystore，不存在时自动生成 debug 密钥）
#   KEYSTORE_PASS 密钥库密码（默认 android，即 Android 标准 debug 密码，非秘密）
set -euo pipefail
cd "$(dirname "$0")"

: "${JAVA_HOME:?请先设置 JAVA_HOME 指向 JDK 17}"
: "${ANDROID_HOME:?请先设置 ANDROID_HOME 指向 Android SDK}"
export PATH="$JAVA_HOME/bin:$PATH"  # d8/apksigner 等包装脚本需要 java 在 PATH 中
BUILD_TOOLS="${BUILD_TOOLS:-$ANDROID_HOME/build-tools/34.0.0}"
PLATFORM="${PLATFORM:-$ANDROID_HOME/platforms/android-34}"
KEYSTORE="${KEYSTORE:-debug.keystore}"
KEYSTORE_PASS="${KEYSTORE_PASS:-android}"
ANDROID_JAR="$PLATFORM/android.jar"

rm -rf build
mkdir -p build/classes build/dex build/assets
cp game.html build/assets/game.html
python3 tools/make_icon.py build/res

"$BUILD_TOOLS/aapt2" compile --dir build/res -o build/compiled.zip
"$BUILD_TOOLS/aapt2" link -o build/unsigned.apk \
    -I "$ANDROID_JAR" \
    --manifest android/AndroidManifest.xml \
    -A build/assets \
    build/compiled.zip

"$JAVA_HOME/bin/javac" -encoding UTF-8 -cp "$ANDROID_JAR" -d build/classes \
    android/src/com/tetopear/godmode/MainActivity.java
"$BUILD_TOOLS/d8" --lib "$ANDROID_JAR" --output build/dex \
    build/classes/com/tetopear/godmode/*.class
python3 -c "
import zipfile
with zipfile.ZipFile('build/unsigned.apk', 'a', zipfile.ZIP_DEFLATED) as z:
    z.write('build/dex/classes.dex', 'classes.dex')
"

"$BUILD_TOOLS/zipalign" -f 4 build/unsigned.apk build/aligned.apk

if [ ! -f "$KEYSTORE" ]; then
    "$JAVA_HOME/bin/keytool" -genkeypair -v \
        -keystore "$KEYSTORE" -storepass "$KEYSTORE_PASS" -keypass "$KEYSTORE_PASS" \
        -alias androiddebugkey -dname "CN=Android Debug,O=Android,C=US" \
        -keyalg RSA -keysize 2048 -validity 10000
fi
"$BUILD_TOOLS/apksigner" sign \
    --ks "$KEYSTORE" --ks-pass "pass:$KEYSTORE_PASS" \
    --out godmode.apk build/aligned.apk
"$BUILD_TOOLS/apksigner" verify godmode.apk
echo "打包完成：godmode.apk"

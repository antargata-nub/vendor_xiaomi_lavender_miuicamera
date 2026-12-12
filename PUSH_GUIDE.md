# Panduan publikasi perubahan lavender

Inventaris diperiksa pada 2026-12-12. Target: ArrowOS 13.1 / Android 13,
`arrow_lavender-userdebug`, Leica Universal 5.0 Beta 8.3. Perintah di bawah
dijalankan manual oleh maintainer, satu blok sesuai repositorinya.

## Repositori dan branch

| Path dari root Android | Tujuan GitHub | Branch publikasi | Isi perubahan lokal |
| --- | --- | --- | --- |
| `vendor/xiaomi/lavender/miuicamera` | `antargata-nub/vendor_xiaomi_lavender_miuicamera` | `5.0-leica-lavender` | Default zoom/EIS, dependensi native, symlink, audit dan dokumentasi |
| `device/xiaomi/lavender` | `antargata-nub/android_device_xiaomi_lavender` | `arrowos-13-ext-hk` | Pemilihan EIS 2.0, state HAL dan include aturan Make port |
| `hardware/qcom-caf/sdm660/audio` | Fork pribadi dari `ArrowOS/android_hardware_qcom_audio` | `arrowos-13-ext-hk` (branch baru) | Dependensi AIDL Power HAL untuk build audio |
| `device/xiaomi/sdm660-common` | `antargata-nub/android_device_xiaomi_sdm660-common` | `arrowos-13-ext-hk` | Perubahan properti grafis yang sudah ada sebelum audit; commit tersendiri bila dipertahankan |

Branch kamera, device dan common saat diperiksa sama dengan remote-tracking
branch lokalnya (`0` ahead / `0` behind), dengan perubahan working tree yang
belum di-stage. Audio berada pada detached HEAD `38735c3`; satu-satunya remote
audio adalah `arrow`, menuju repositori ArrowOS. Keberadaan fork audio pribadi
belum diverifikasi; contoh URL fork di bawah perlu disesuaikan dengan fork Anda.

`vendor/xiaomi/lavender` adalah repositori induk yang berbeda. Status
`?? miuicamera/` di sana menunjukkan checkout port yang bersarang. Jalankan
staging port dari `vendor/xiaomi/lavender/miuicamera`; memasukkannya dengan
`git add .` dari induk dapat membuat gitlink tanpa konfigurasi submodule.

## Isi perubahan yang siap direview

- Device: memilih `IS_TYPE_EIS_2_0` melalui `is_type=4` dan
  `is_type_preview=4`; menginisialisasi serta mereset `m_bEisSupported` sebelum
  memeriksa kemampuan sensor. HAL tetap memeriksa dukungan sensor dan permintaan
  stabilisasi aplikasi.
- Leica: mengaktifkan Universal settings untuk jalur tombol digital zoom 1x/2x,
  serta default EIS video belakang normal dan fitur `camera_movie_solid`.
- Native: memasang runtime C++ ARM64 dari APK Leica yang sudah tersedia untuk
  memenuhi dependensi SNPE; menjadikan SNPE/runtime modul vendor dengan ELF check.
- Native: menyediakan lookup kalibrasi `libmpbase.so` melalui symlink ke
  `libgallery_mpbase.so` yang sudah ada, serta dependensi untuk sembilan symlink
  MiuiExtraPhoto. Device meng-include aturan Make port secara eksplisit agar
  aturan tersebut masuk build.
- Audio: memakai `android.hardware.power-V1-ndk` supaya header AIDL `Boost.h`
  tersedia saat mengompilasi `audio_perf.cpp`.
- Dokumentasi/tool: audit ZIP HyperOS, sumber/checksum blob, investigasi engine,
  pengumpul diagnostik ADB, langkah uji dan pemulihan build pada ServerHive.

Audit ZIP menemukan 129 file dan 97 ELF, tanpa engine kamera/EIS atau ekspor
`MI_open_lib` yang dibutuhkan. Tidak ada file ZIP tersebut yang menjadi input
ROM. Parallel processing/MiVi2 serta default EIS depan, 4K dan 60 fps tetap
nonaktif sambil menunggu integrasi dan uji perangkat.

## Validasi untuk deskripsi commit/release

- Audio ARM32/ARM64: compile, link dan install berhasil, exit code `0`.
- Kamera: 14151 langkah build modul berhasil, exit code `0`; HAL, APK, overlay,
  JNI, SNPE/runtime, properti dan sepuluh symlink output sudah diperiksa.
- Pemulihan Soong/Kati: target `nothing` berhasil setelah membatasi resource
  build. Simulasi `bacon` dengan `NINJA_ARGS=-n` menjadwalkan 117318 pekerjaan dan
  berhasil, exit code `0`.
- Checksum provenance, Git LFS, syntax tool/XML dan pemeriksaan whitespace lolos.

Catatan ini belum memiliki hasil kompilasi/pengemasan `bacon` penuh yang
diverifikasi. Pengujian HP juga belum dilakukan. Gunakan keterangan seperti
"correct EIS configuration" atau "enable EIS defaults"; hasil rekaman yang
stabil, capture, portrait/night/48 MP dan kestabilan runtime masih perlu diuji.
Rincian bukti ada di [CHANGELOG.md](CHANGELOG.md) dan
[BLOB_AUDIT.md](BLOB_AUDIT.md).

## 1. Port Leica

```bash
cd ~/arrow/vendor/xiaomi/lavender/miuicamera
git status --short --branch
git remote -v
git log --oneline -10
git diff
git diff --cached
sha256sum -c camera-blob-provenance.sha256
git lfs fsck
git diff --check
```

Setelah meninjau diff dan file baru, stage daftar berikut. File runtime baru
dicakup `.gitattributes` yang sudah mengatur `*.so` dan `*.apk` sebagai Git LFS.

```bash
git add -- Android.bp Android.mk config.mk README.md
git add -- configs/device_features/lavender.xml
git add -- overlays/MiuiCameraOverlayLavender/res/values/config.xml
git add -- proprietary/vendor/lib64/libc++_shared.so
git add -- BLOB_AUDIT.md CHANGELOG.md PARALLEL_PROCESSING.md PUSH_GUIDE.md
git add -- camera-blob-provenance.sha256 parallel-processing-donor.sha256
git add -- tools/audit_blob_zip.py tools/collect_camera_diagnostics.sh
git diff --cached --check
git diff --cached --stat
git diff --cached
git show :proprietary/vendor/lib64/libc++_shared.so
git lfs status
```

`git show` di atas harus menampilkan pointer LFS dengan
`oid sha256:f1ce8bc0759504421da60393b8654cce473973615416254e68255306ec913222`
dan `size 911696`. Setelah staged diff sesuai, commit dan push:

```bash
git commit -m "lavender: fix Leica zoom, EIS defaults and native dependencies" \
  -m "Use Universal settings for digital zoom and enable normal rear-video EIS defaults. Package the APK's ARM64 C++ runtime with SNPE and install calibration and MiuiExtraPhoto library links with build dependencies." \
  -m "Record blob provenance, processing limits, diagnostic tools and build validation. Camera module builds and installed-output checks pass; device capture and EIS tests are pending."
git lfs fsck
git lfs push origin 5.0-leica-lavender
git push origin 5.0-leica-lavender
```

Push LFS dan Git perlu sama-sama berhasil agar checkout lain mendapat runtime
baru dan APK/library port. Tidak perlu mengulang `git lfs track` untuk ekstensi
yang sudah terdaftar.

## 2. Device lavender

```bash
cd ~/arrow/device/xiaomi/lavender
git status --short --branch
git remote -v
git log --oneline -10
git diff
git diff --cached
git diff --check
git add -- Android.mk README.md
git add -- camera/QCamera2/HAL3/QCamera3HWI.cpp properties/vendor.prop
git diff --cached --check
git diff --cached
```

```bash
git commit -m "lavender: select EIS 2.0 and install Leica native links" \
  -m "Select the existing QCamera EIS 2.0 mode and initialize/reset its sensor capability state. Include the nested Leica Make rules so calibration and MiuiExtraPhoto links enter the build." \
  -m "Validated the ARM32 camera HAL and matching Leica outputs. Rear 1080p30 EIS still requires a device test with the companion camera-port changes."
git push origin arrowos-13-ext-hk
```

Commit device ini berpasangan dengan commit port Leica pada langkah 1.

## 3. Audio SDM660

Buat fork dari <https://github.com/ArrowOS/android_hardware_qcom_audio> melalui
GitHub. Contoh di bawah memakai
`https://github.com/antargata-nub/android_hardware_qcom_audio.git`; ganti URL
jika nama fork/akun berbeda. Branch baru dibuat dari checkout saat ini yang
berbasis `arrow-13.1-caf-sdm660`.

```bash
cd ~/arrow/hardware/qcom-caf/sdm660/audio
git status --short --branch
git remote -v
git log --oneline -10
git diff
git diff --cached
git switch -c arrowos-13-ext-hk
git add -- hal/Android.mk
git diff --cached --check
git diff --cached
```

```bash
git commit -m "hal: link the Power HAL NDK interface exporting AIDL headers" \
  -m "Replace android.hardware.power-V1-ndk_platform with android.hardware.power-V1-ndk so audio_perf.cpp can include aidl/android/hardware/power/Boost.h. Both SDM660 audio variants compile, link and install successfully."
git remote add personal https://github.com/antargata-nub/android_hardware_qcom_audio.git
git push -u personal arrowos-13-ext-hk
```

Perintah `switch -c` dan `remote add` di atas untuk dijalankan satu kali. Jika
melanjutkan langkah yang sebelumnya sudah berhasil, gunakan branch/remote yang
sudah dibuat. Remote `arrow` tetap menunjuk sumber upstream.

Agar checkout berikutnya mendapatkan fix audio, manifest perlu menggunakan fork
dan branch tersebut. Contoh berikut dapat disimpan manual sebagai
`.repo/local_manifests/lavender-camera.xml` dari root Android setelah push.
`extend-project` dibatasi path SDM660 karena nama proyek audio dipakai beberapa SoC.
Port Leica juga didaftarkan pada path bersarangnya. Sesuaikan URL/nama fork
audio; daftarkan device dan vendor lavender memakai repo/branch pada tabel
sesuai manifest atau metode checkout Anda.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<manifest>
  <remote name="lavender-personal" fetch="https://github.com/antargata-nub" />
  <extend-project name="android_hardware_qcom_audio"
                  path="hardware/qcom-caf/sdm660/audio"
                  remote="lavender-personal"
                  revision="refs/heads/arrowos-13-ext-hk" />
  <project name="vendor_xiaomi_lavender_miuicamera"
           path="vendor/xiaomi/lavender/miuicamera"
           remote="lavender-personal"
           revision="refs/heads/5.0-leica-lavender" />
</manifest>
```

File di `.repo/local_manifests` perlu disimpan/dipublikasikan dalam repositori
manifest yang Anda pakai untuk membagikan konfigurasi checkout. Mengedit
`.repo/manifest.xml` langsung tidak mempertahankan override ini.

## 4. Perubahan grafis sebelumnya, bila dipertahankan

`device/xiaomi/sdm660-common/properties/system.prop` memiliki perubahan
`ro.config.avoid_gfx_accel=true` menjadi `false`. Perubahan ini sudah ada sebelum
audit kamera. Efek grafis/performa/daya pada HP belum divalidasi dalam sesi ini.
Jika ingin mempublikasikannya, gunakan commit tersendiri:

```bash
cd ~/arrow/device/xiaomi/sdm660-common
git status --short --branch
git remote -v
git log --oneline -10
git diff -- properties/system.prop
git diff --cached
git add -- properties/system.prop
git diff --cached --check
git diff --cached
git commit -m "sdm660-common: disable graphics acceleration avoidance" \
  -m "Set ro.config.avoid_gfx_accel to false. This records the existing graphics property change; runtime rendering, performance and power effects require device validation."
git push origin arrowos-13-ext-hk
```

## Perubahan lain yang ditemukan

`build/soong/ui/build/rbe.go` juga memiliki perubahan lokal satu baris: teks
`rbe bootstrap with shutdown failed` diganti menjadi
`soong bootstrap with shutdown failed`. Lokasinya tetap di `stopRBE()`, sehingga
label baru dapat menyesatkan diagnosis. Ini perubahan pesan saja; perintah
pemulihan build memakai CPU affinity, jumlah job dan konfigurasi RBE yang dicatat
di README. Tinjau perubahan pesan tersebut tersendiri bila hendak
mempublikasikannya. Perubahan ini tidak dimasukkan ke daftar staging di atas.

Perbaikan berikut sudah ada dalam riwayat lokal, dan HEAD repo terkait saat
inventaris sama dengan remote-tracking branch lokalnya:

| Repo | Commit | Konteks |
| --- | --- | --- |
| device lavender | `cf5bd1d` | Lights HAL, kamera, OTG, GCam dan properti ext |
| device lavender | `05bb0c5` | Integrasi opsional Leica |
| device lavender | `150f672` | Properti enable EIS awal; commit baru melengkapi pemilihan tipe EIS |
| port Leica | `b864fa2` | Adaptasi port ginkgo ke lavender |
| common SDM660 | `45992482` | Kamera HAL, OTG fstab dan RAW10 flag |
| display SDM660 | `3ff38ecc` | Alignment RAW10/RAW12 gralloc untuk GCam |

Display tidak memiliki diff working tree baru. Induk vendor lavender juga tidak
memiliki perubahan tracked baru. Dolby, banner dan fingerprint tampak dalam
riwayat device/common yang sudah ada; panduan ini menangani diff lokal yang
tercantum di atas. Log/disassembly/donor di `/tmp/opencode` serta direktori
`out` tidak menjadi file publikasi source.

Setelah setiap push, periksa `git status --short --branch` dan
`git log -1 --oneline` dari repo tersebut. Pesan commit yang disarankan mencakup
hasil yang sudah diperiksa dan batas pengujian perangkat.

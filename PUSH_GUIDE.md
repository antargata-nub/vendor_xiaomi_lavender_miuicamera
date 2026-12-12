# Panduan commit dan push manual perbaikan lavender

Status diperiksa pada 2026-12-12 untuk ArrowOS 13.1 / Android 13,
`arrow_lavender-userdebug`, Leica Universal 5.0 Beta 8.3. Perubahan terbaru masih
berada di working tree port Leica; belum ada commit baru untuk integrasi parallel
dan perbaikan crash JPEG. Perintah di dokumen ini dijalankan manual oleh maintainer.

## Commit yang sudah ada

| Path dari root Android | Branch / remote | Commit | Isi fix |
| --- | --- | --- | --- |
| `vendor/xiaomi/lavender/miuicamera` | `5.0-leica-lavender` / `origin` | `8c30078` | Zoom Universal, default EIS, dependensi native dan symlink Leica |
| `device/xiaomi/lavender` | `arrowos-13-ext-hk` / `origin` | `e593b85` | Pemilihan EIS 2.0, state HAL dan include aturan Make port |
| `hardware/qcom-caf/sdm660/audio` | `arrow-hk` / `personal` | `d277b229` | Dependensi AIDL Power HAL untuk header build audio |
| `device/xiaomi/sdm660-common` | `arrowos-13-ext-hk` / `origin` | `bf7085f2` | Menonaktifkan graphics acceleration avoidance |

Keempat HEAD sesuai remote-tracking lokalnya saat pemeriksaan, tanpa commit
lokal tambahan. Device, audio dan common memiliki working tree bersih. Daftar ini
menggunakan referensi Git lokal; pemeriksaan ini tidak melakukan fetch.

Remote yang terpasang:

| Repo | URL remote untuk push |
| --- | --- |
| Port Leica | `https://github.com/antargata-nub/vendor_xiaomi_lavender_miuicamera.git` |
| Device lavender | `https://github.com/antargata-nub/android_device_xiaomi_lavender.git` |
| Audio SDM660 (`personal`) | `https://github.com/antargata-nub/android_hardware_qcom-caf_audio.git` |
| Common SDM660 | `https://github.com/antargata-nub/android_device_xiaomi_sdm660-common.git` |

## Commit baru yang disarankan

```text
lavender: integrate parallel engine and fix JPEG reprocessing
```

Isi perubahan yang belum di-commit:

1. **Integrasi engine parallel ARM64.** Memasang `libmialgoengine.so` dan 20
   library pendamping dari donor Raphael, dua aset bokeh, modul dengan ELF checks,
   label SP-HAL, importer dengan checksum dan probe loader. Lima library menerima
   penyesuaian 19 entri versi simbol untuk provider Android 13/SDM660.
2. **Perbaikan crash JPEG setelah capture parallel.** Log pengguna menunjukkan
   sembilan crash `JpegEncoderThread` saat membuka kamera virtual ID `-1`.
   Genrule menghasilkan APK yang memilih `SOFTWARE_CODEC` bawaan, dengan patch
   satu byte instruksi setelah memverifikasi hash APK/DEX. Hasil build tetap
   ditandatangani memakai sertifikat platform ROM.
3. **Diagnostik dan dokumentasi.** Collector mendukung `--record`, crash buffer,
   exit-info, DropBox, memori dan probe parallel. Dokumentasi mencatat sumber
   blob, diagnosis, hasil validasi serta pengujian lanjutan pada perangkat.

Semua perubahan tersebut ada di repo port Leica. File `Android.bp` dan beberapa
dokumen memuat integrasi engine sekaligus perbaikan encoder, sehingga daftar
staging di bawah menghasilkan satu commit yang mencakup keadaan build saat ini.

## Review dan pemeriksaan

Jalankan dari repo port:

```bash
cd /home/ganendra4u/arrow/vendor/xiaomi/lavender/miuicamera
git status --short --branch
git remote -v
git log --oneline -10
git diff
git diff --cached
git diff --check
sha256sum -c camera-blob-provenance.sha256
python3 tools/import_parallel_blobs.py
python3 tools/test_patch_miuicamera_reprocessor.py
git lfs fsck
```

Importer memverifikasi file yang sudah tersedia; bila ada file yang hilang,
importer mengunduh revisi donor yang dipatok dan memeriksa hash-nya. Konten yang
berbeda ditolak. Default parallel utama tetap `false` untuk pengujian opt-in.

## Stage dan commit

Daftar ini memasukkan 21 library baru, dua aset dan semua aturan/tool yang
dibutuhkan untuk mereproduksi build. Direktori `proprietary/vendor/lib64/` saat
inventaris hanya memiliki tambahan payload parallel yang disebut di atas.

```bash
git add -- \
  .gitattributes Android.bp Android.mk config.mk parallel-processing.mk \
  parallel-processing-assets.sha256 parallel-processing-fixups.sha256 \
  proprietary/vendor/lib64/ \
  proprietary/vendor/etc/camera/mibokeh_855_opencl.bin \
  proprietary/vendor/etc/camera/mibokeh_855_parameter.bin \
  overlays/MiuiCameraOverlayLavender/res/values/config.xml \
  sepolicy/vendor/file_contexts \
  tools/import_parallel_blobs.py tools/leica_parallel_probe.cpp \
  tools/collect_camera_diagnostics.sh \
  tools/patch_miuicamera_reprocessor.py \
  tools/test_patch_miuicamera_reprocessor.py \
  README.md PARALLEL_PROCESSING.md BLOB_AUDIT.md CHANGELOG.md PUSH_GUIDE.md

git diff --cached --check
git diff --cached --stat
git diff --cached
git lfs status
git show :proprietary/vendor/lib64/libmialgoengine.so

git commit -m "lavender: integrate parallel engine and fix JPEG reprocessing" \
  -m "Install the pinned ARM64 Raphael engine, algorithm dependencies and bokeh assets with ELF checks, SP-HAL labels and reproducible symbol-version fixups." \
  -m "Select the APK's existing software JPEG reprocessor to avoid opening virtual camera ID -1 after parallel capture. Add crash diagnostics, regression checks and device test instructions." \
  -m "Native and policy module checks pass. MiuiCamera builds and APK payload/signature verification pass; repeated capture with the new encoder still requires device validation."
```

`git show` untuk engine harus menampilkan pointer Git LFS, termasuk:

```text
oid sha256:f61285fa4cdd5fce4510609668722bcc334e255f33600bce568a7ed2b5268ad4
```

Aturan `.gitattributes` mencakup semua `.so` dan kedua aset `.bin`. APK sumber
tetap menggunakan hash aslinya. APK hasil patch dibuat di direktori `out` oleh
build, sehingga file yang disimpan di Git adalah tool dan aturan pembuatannya.

## Push manual

Setelah commit, kirim objek Git LFS dan branch port Leica:

```bash
git lfs fsck
git lfs push origin 5.0-leica-lavender
git push origin 5.0-leica-lavender
git status --short --branch
git log -1 --oneline
```

Jalankan perintah port dari `vendor/xiaomi/lavender/miuicamera`. Ini repo bersarang
yang berbeda dari `vendor/xiaomi/lavender`; status `?? miuicamera/` pada induk
menunjukkan checkout tersebut.

## Bukti validasi untuk deskripsi commit

- Engine/dependensi ARM64, overlay, probe, aset dan policy: build exit `0`,
  296,4 detik, 458 langkah; pemeriksaan ELF dan SELinux lolos. Output mencocokkan
  25 checksum dan label SP-HAL pada 29 library di rantai dependensi.
- Patch JPEG: lima pengujian host lolos; build `MiuiCamera` exit `0`, 338,1 detik,
  187 langkah. Disassembly factory hanya berbeda pada konstanta `0` menjadi `2`.
  Seluruh 11.680 member sumber lainnya cocok, CRC ZIP dan tanda tangan v3 valid.
- Pengguna telah mencoba parallel capture dan memasok log crash. Patch encoder
  baru perlu diuji pada HP dengan log `reprocessorType = SOFTWARE_CODEC`, foto
  yang dapat dibuka dan capture berulang. Encoder software dapat menambah waktu,
  CPU dan memori. ZIP ROM lengkap belum dikemas ulang oleh validasi modul ini.

Rincian ada di [PARALLEL_PROCESSING.md](PARALLEL_PROCESSING.md),
[BLOB_AUDIT.md](BLOB_AUDIT.md) dan [CHANGELOG.md](CHANGELOG.md).

## Perubahan lain di workspace

`build/soong/ui/build/rbe.go` memiliki perubahan lokal satu baris pada teks log
shutdown RBE. File tersebut berada di repo berbeda dan tidak diperlukan oleh
perbaikan kamera di atas.

Riwayat fix sebelumnya juga mencakup `cf5bd1d` (device: lights, kamera, OTG,
GCam), `05bb0c5` (integrasi opsional Leica), `150f672` (enable EIS awal),
`b864fa2` (adaptasi port Leica), `45992482` (common: kamera/OTG/RAW10) dan
`3ff38ecc` (display: alignment RAW10/RAW12). Perbaikan-perbaikan itu sudah ada
sebelum rangkaian perubahan parallel di atas.

# Catatan perubahan lavender / Leica

## Inventaris untuk publikasi manual

[PUSH_GUIDE.md](PUSH_GUIDE.md) memuat repo/branch/remote yang diperiksa, daftar
staging eksplisit, pesan commit per konteks, Git LFS dan langkah push manual.
Perbaikan kamera memerlukan pasangan commit port Leica dan device lavender;
perbaikan build audio berada pada repo ketiga yang perlu dipublikasikan ke fork.

Ada dua perubahan lokal tambahan yang ditemukan saat inventaris: properti
`ro.config.avoid_gfx_accel` di common SDM660 dan teks pesan shutdown RBE pada
`build/soong/ui/build/rbe.go`. Panduan mencatat konteks keduanya. Riwayat commit
untuk lights, OTG, GCam/RAW10 dan integrasi awal Leica juga dicantumkan agar
status perbaikan lama dan diff yang belum di-commit dapat diperiksa.

## 2026-12-12 — Pemulihan analisis build pada host

Percobaan `m bacon` pukul 12:10 berhenti ketika `soong_build` menghasilkan
`out/soong/build.ninja`. Output terakhir hanya `Terminated`, tanpa error module,
sintaks atau compiler. Pesan ini menunjukkan proses menerima sinyal terminasi;
pengirim sinyal tidak tercatat pada log yang dapat diakses. Counter cgroup
`oom_kill` bernilai `0`, sehingga penyebabnya tidak dinyatakan sebagai OOM kill.

Saat diagnosis, akun ServerHive memiliki kuota CPU `1680000/100000` (sekitar
16,8 CPU) dan `memory.max=51539607552` (48 GiB). Build otomatis membaca kapasitas
seluruh host dan memilih 98 pekerjaan lokal, dengan 500 pekerjaan remote ketika
RBE aktif. Load host saat itu mendekati 500. Pemulihan memakai 12 pekerjaan lokal,
CPU affinity `0-15` untuk membatasi thread Blueprint, dan `USE_RBE=false` agar
konfigurasi wrapper konsisten dengan verifikasi kamera sebelumnya. Parameter
host dan perintah pemulihan dicatat dalam `README.md` port; source ROM tidak
memerlukan perubahan untuk tahap analisis yang gagal ini.

```bash
USE_RBE=false taskset -c 0-15 build/soong/soong_ui.bash --make-mode -j12 nothing
```

Perintah tersebut berhasil dengan exit code `0` dalam 287,2 detik: Soong selesai
membaca `Android.bp`, menghasilkan `build.ninja`, dan target `nothing` melaporkan
`Successfully read the makefiles.` Counter cgroup OOM/max tidak bertambah selama
pemeriksaan. Bukti lokal tersedia di `/tmp/opencode/lavender-recovery-nothing.json`
dan `/tmp/opencode/lavender-recovery-nothing.log`. Log kegagalan asli disimpan
sebagai `/tmp/opencode/lavender-bacon-failure-error.log`,
`/tmp/opencode/lavender-bacon-failure-soong.log` dan
`/tmp/opencode/lavender-bacon-failure-verbose.log.gz`.

Pemeriksaan graph `bacon` dengan konfigurasi yang sama dan `NINJA_ARGS=-n` juga
berhasil, exit code `0` dalam 160,1 detik. Ninja dapat menjadwalkan 117318
pekerjaan sampai target pengemasan tanpa error dependensi/target yang hilang;
`out/error.log` kosong. Hasil tersedia di
`/tmp/opencode/lavender-recovery-bacon-dry-run.json` dan
`/tmp/opencode/lavender-recovery-bacon-dry-run.log`. Ini simulasi graph, sehingga
tidak membuktikan seluruh kompilasi atau pengemasan ROM berhasil dan tidak
menghasilkan ZIP ROM baru.

Untuk melanjutkan kompilasi ROM pada host ini dari environment lavender:

```bash
USE_RBE=false taskset -c 0-15 build/soong/soong_ui.bash --make-mode -j12 bacon
```

## 2026-12-12 — EIS, audit ZIP dan dependensi native

Target: ArrowOS 13.1, `arrow_lavender-userdebug`, Leica Universal 5.0 Beta 8.3.
Perubahan tersebar di repositori port kamera dan device tree. Keduanya perlu
dipublikasikan agar hasil build dapat direproduksi.

### Repositori `vendor/xiaomi/lavender/miuicamera`

| File | Perubahan dan alasan |
| --- | --- |
| `Android.bp` | Menambahkan modul vendor ARM64 `libc++_shared_miuicamera` dan `libSNPE_miuicamera`, lengkap dengan dependensi ELF. Nama file terpasang tetap `libc++_shared.so` dan `libSNPE.so`. |
| `config.mk` | Memasang kedua modul tersebut; mengganti salinan SNPE lewat `PRODUCT_COPY_FILES` dengan modul yang menjalankan pemeriksaan ELF. |
| `Android.mk` | Menambahkan symlink `/system/lib64/libmpbase.so -> libgallery_mpbase.so` khusus lavender saat Leica aktif, serta dependensi target library untuk symlink MiuiExtraPhoto. Ini memenuhi lookup library kalibrasi menggunakan implementasi MMem yang sudah tersedia. |
| `proprietary/vendor/lib64/libc++_shared.so` | Blob baru, 911696 byte, diekstrak tanpa modifikasi dari `lib/arm64-v8a/libc++_shared.so` di APK Leica yang sudah ada. Dicakup aturan Git LFS `*.so`. |
| `overlays/MiuiCameraOverlayLavender/res/values/config.xml` | Mengaktifkan default dukungan EIS Universal dan preferensi stabilisasi video normal. Mempertahankan perbaikan Universal settings/zoom dari pekerjaan sebelumnya. |
| `configs/device_features/lavender.xml` | Mengaktifkan `support_camera_movie_solid` agar konfigurasi fitur konsisten dengan EIS video normal. |
| `README.md` | Memperbarui status EIS/dependensi, cara build, pengujian EIS 1080p30, pemeriksaan properti lama dan pengumpulan log. |
| `BLOB_AUDIT.md` | Audit ZIP pengguna, alasan pemilihan library, sumber/checksum blob, dan batas pemeriksaan statis. |
| `camera-blob-provenance.sha256` | Checksum APK sumber, SNPE, mpbase gallery dan runtime baru. |
| `tools/audit_blob_zip.py` | Tool audit ZIP: CRC, SHA-256 setiap file, arsitektur ELF, SONAME, `DT_NEEDED`, dan pencarian ekspor `MI_open_lib`. |
| `tools/collect_camera_diagnostics.sh` | Pengumpulan dump kamera, paket, properti EIS, resource overlay dan logcat melalui ADB. |
| `PARALLEL_PROCESSING.md` | Mempertahankan investigasi donor sebelumnya dan menambahkan hasil audit ZIP serta hubungan dengan perbaikan native. |
| `parallel-processing-donor.sha256` | Manifest donor dari investigasi sebelumnya; blob engine donor tidak menjadi input build port ini. |
| `CHANGELOG.md` | Catatan ini. |
| `PUSH_GUIDE.md` | Inventaris repo/branch, daftar staging, pesan commit dan langkah publikasi manual; mencatat perubahan lokal tambahan dan perbaikan yang sudah ada di riwayat. |

Sumber dan checksum blob baru ada di `BLOB_AUDIT.md`. Tidak ada file dari
`Blobs_Custom_HyperOS_NM_Module.zip` yang diimpor: isinya layanan vendor MIUI,
bukan engine kamera/EIS yang dibutuhkan. Audit lengkapnya dapat diulang dengan
tool yang disertakan.

### Repositori `device/xiaomi/lavender`

| File | Perubahan dan alasan |
| --- | --- |
| `Android.mk` | Meng-include aturan Make port Leica secara eksplisit. Pemindaian Make berhenti di `vendor/xiaomi/lavender/Android.mk`, sehingga aturan symlink port yang berada di bawahnya sebelumnya tidak terbaca. |
| `properties/vendor.prop` | Menambahkan `persist.vendor.camera.is_type=4` dan `persist.vendor.camera.is_type_preview=4` untuk memilih EIS 2.0. Sebelumnya HAL3 membaca default `is_type=0`, yang membuat syarat `setEis` gagal meskipun properti enable bernilai 1. |
| `camera/QCamera2/HAL3/QCamera3HWI.cpp` | Menginisialisasi `m_bEisSupported=false` di konstruktor dan meresetnya sebelum memeriksa kemampuan sensor pada konfigurasi stream. |
| `README.md` | Menjelaskan pasangan perubahan device/vendor dan langkah uji EIS. |

Pilihan EIS pada device tree juga berlaku untuk aplikasi lain yang meminta
stabilisasi standar Android. HAL tetap memeriksa kemampuan sensor, stream video,
ukuran stream, dan permintaan `CONTROL_VIDEO_STABILIZATION_MODE` dari aplikasi.

### Perbaikan build dari pekerjaan sebelumnya

Repositori `hardware/qcom-caf/sdm660/audio`, file `hal/Android.mk`: mengganti
`android.hardware.power-V1-ndk_platform` dengan `android.hardware.power-V1-ndk`
agar header AIDL `Boost.h` diekspor. Kedua target audio ARM32/ARM64 telah dibangun
berhasil. Perubahan satu baris tersebut masih perlu disertakan bila belum
dipublikasikan.

Perubahan yang sudah ada di `device/xiaomi/sdm660-common/properties/system.prop`
sebelum audit ini bukan bagian dari perbaikan kamera ini.

### Verifikasi

Perintah build yang dipakai dari root source Android:

```bash
export WITH_LAVENDER_LEICA_CAMERA=true
source build/envsetup.sh
lunch arrow_lavender-userdebug
USE_RBE=false m -j12 camera.sdm660 MiuiCamera MiuiExtraPhoto MiuiCameraOverlayLavender \
    libcamera_algoup_jni.xiaomi libcamera_jpegutil_jni.xiaomi libcamera_mianode_jni.xiaomi \
    libSNPE_miuicamera libc++_shared_miuicamera \
    "$ANDROID_PRODUCT_OUT/system/lib64/libmpbase.so" \
    "$ANDROID_PRODUCT_OUT/system/priv-app/MiuiExtraPhoto/lib/arm64/librefocus.so" \
    "$ANDROID_PRODUCT_OUT/system/etc/device_features/lavender.xml" \
    "$ANDROID_PRODUCT_OUT/vendor/build.prop"
```

Build modul di atas selesai berhasil pada 2026-12-12 dengan exit code `0`,
14151 langkah Ninja dan durasi 2217,9 detik (sekitar 37 menit). Verifikasi output
juga lolos: HAL kamera ARM32, tiga JNI ARM64, SNPE/runtime ARM64 dengan checksum
yang cocok dengan source, APK MiuiCamera/MiuiExtraPhoto, sepuluh symlink native,
feature XML, tiga properti EIS tanpa duplikasi, serta nilai default di APK overlay
yang terpasang. Bukti lokal tersedia di
`/tmp/opencode/lavender-leica-build-check.json`,
`/tmp/opencode/lavender-leica-build-check.log` dan
`/tmp/opencode/lavender-leica-output-check.json`.

Pemeriksaan checksum, Git LFS dan `git diff --check` telah lolos. Dump konfigurasi
produk memastikan paket, namespace dan file salinan Leica tersedia saat flag
aktif serta tidak diwarisi saat `WITH_LAVENDER_LEICA_CAMERA=false`. Verifikasi
ini mencakup build modul dan file yang terpasang di output; ZIP ROM penuh belum
dibangun ulang. Tidak ada perangkat ADB yang terhubung saat perubahan dibuat,
sehingga hasil capture/EIS pada HP belum diuji.

### Build ROM dan uji perangkat

Lanjutkan build ROM dari environment lavender; untuk ServerHive gunakan perintah
dengan batas resource pada bagian pemulihan build di atas. Perubahan ini tidak
memerlukan clean build. Flash hasil ROM lengkap agar HAL, vendor properties,
library dan overlay yang diuji merupakan pasangan yang sama.

Jalankan satu proses build pada direktori `out` yang sama. Jika muncul timeout
`out/.lock`, periksa pemegangnya dengan `fuser -v "$OUT_DIR/.lock"` (atau
`fuser -v out/.lock` bila `OUT_DIR` tidak diatur), lalu tunggu build tersebut
selesai sebelum mengulang perintah. Lock dilepas otomatis ketika proses selesai;
jangan menghapus file `.lock` untuk melewati build yang masih aktif. Peringatan
RBE tentang path `OUT_DIR` bukan penyebab timeout lock.

Uji foto/preview depan-belakang, tombol 1x/2x dan pinch zoom, flash/fokus, video
1080p30 dengan audio, serta EIS off/on pada adegan yang sama. Setelah membuka
mode yang bermasalah, jalankan:

```bash
bash tools/collect_camera_diagnostics.sh /tmp/lavender-camera-diagnostics
```

Parallel processing, MiVi2, EIS depan, 4K EIS dan 60 fps EIS tidak diaktifkan
sebagai default. Kebutuhan engine/metadata mode lanjutan dijelaskan pada
`PARALLEL_PROCESSING.md`; perbaikan dua dependensi native tidak menyelesaikan
kontrak pemrosesan frame tersebut.

### Untuk push GitHub

Tinjau dan commit perubahan di masing-masing repositori di atas. Pada repositori
port, pastikan `proprietary/vendor/lib64/libc++_shared.so` ikut di-stage dengan
Git LFS; aturan `.gitattributes` yang sudah ada mencakupnya. Gunakan
`sha256sum -c camera-blob-provenance.sha256`, `git lfs fsck`, `git diff --check`,
dan `git status --short` sebelum commit/push. File log dan hasil disassembly di
`/tmp/opencode` bukan input repositori.

Perintah staging/commit/push manual yang mengikuti branch dan remote checkout
ini tersedia di [PUSH_GUIDE.md](PUSH_GUIDE.md). Repo audio masih detached HEAD
dan memakai remote upstream ArrowOS; panduan menjelaskan branch lokal, fork
tujuan serta override manifest untuk mempertahankan fix pada checkout berikutnya.

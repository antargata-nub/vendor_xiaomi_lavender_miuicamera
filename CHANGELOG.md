# Catatan perubahan lavender / Leica

## 2026-12-13 — Pemilihan encoder capture dan warna I420 watermark Leica

Pengguna mengoreksi hasil uji ROM dengan `7eab12e`: parallel ON + watermark Leica
memberi warna salah tanpa FC; watermark biasa dan OFF memberi warna normal tetapi
FC. Parallel OFF normal pada ketiganya. Log baru `parallel-watermark-off.txt`
menunjukkan default startup sudah `SOFTWARE_CODEC`, lalu proses yang sama memilih
`VIRTUAL_CAMERA` ketika setup/capture dan crash saat membuka ID `-1`.

`LocalParallelService.l()` memilih encoder sendiri dari konfigurasi `d7`, sehingga
patch default factory sebelumnya belum mencakup capture. Patcher build sekarang
juga mengganti indeks enum di `classes.dex` menjadi `2` (`SOFTWARE_CODEC`), dengan
verifikasi SHA-256 DEX/blok dan checksum DEX terpisah.

Warna Leica memakai converter berbeda, `ImageUtil.f(Image)`, yang dapat membalik
U/V ketika metadata Xiaomi tidak tersedia. Body converter sekarang membaca plane
Android Y/U/V memakai row/pixel stride masing-masing dan menyusun I420. Pembacaan
indeks absolut mempertahankan posisi buffer; ukuran tetap frame penuh sesuai
dimensi yang dipakai `CvWatermarkUtil` untuk crop berikutnya. Tidak perlu frame
NV21 perantara. Dugaan penyebab warna masih perlu pembandingan foto di HP.

Delapan tes host lolos, termasuk menjalankan instruksi converter dengan sampel
Y/U/V berbeda, padding, chroma planar/interleaved dan buffer bersama NV21.
Disassembly/reassembly lima kelas terkait lolos. Perbandingan ART tidak menambah
hard error; tiga error profil bawaan APK tetap ada. Bukti bytecode:
`/tmp/opencode/lavender-i420-bytecode-check.json`.

Build modul `MiuiCamera` berhasil (exit `0`, 275,6 detik, 186 langkah). Kedua DEX
APK terpasang cocok dengan hasil patch yang diuji; CRC ZIP, kesamaan 11.679 member
lain dan tanda tangan platform v3 lolos. Laporan:
`/tmp/opencode/lavender-i420-build-check.json` dan
`/tmp/opencode/lavender-i420-output-check.json`. APK baru siap masuk rebuild ROM;
ZIP ROM belum dikemas pada tahap ini. Retest warna Leica, ketiga pilihan watermark,
capture berulang dan latensi tetap diperlukan setelah flash.

## 2026-12-12 — Normalisasi YUV encoder software dan area watermark

Laporan awal setelah fix pemilihan encoder menyebut Photo parallel dengan watermark
Leica dapat menyimpan foto, tetapi warna salah meskipun watermark dimatikan dan
watermark biasa masih FC. Belum ada log baru untuk mengidentifikasi exception
watermark biasa pada saat itu. Koreksi hasil uji dan log lanjutan dicatat di atas.

`tools/patch_miuicamera_reprocessor.py` sekarang mengganti salinan buffer mentah
pada `SoftwareCodecReprocessor.doCompress()` dan helper penyimpan area watermark
dengan converter NV21 bawaan APK yang membaca Y, U, V beserta row/pixel stride.
Dimensi JPEG mengikuti crop gambar; koordinat area watermark diterjemahkan ke
crop memakai Rect lokal. Blok pengganti diisi NOP hingga ukuran semula, sehingga
offset DEX tetap. APK sumber tetap dipakai sebagai input yang diverifikasi hash.

Lima tes host yang diperbarui lolos. Build modul `MiuiCamera` berhasil (exit code
`0`, 221,5 detik, 189 langkah). APK output memuat DEX hasil patch yang tepat;
disassembly/reassembly kelas terkait, CRC ZIP, kesamaan 11.680 member lainnya dan
tanda tangan v3 lolos. Perbandingan ART tidak menambah hard error pada kelas yang
diubah; verifikasi seluruh APK tetap berhenti pada tiga error profil perangkat
lain yang juga ada di APK sumber. Laporan ada di
`/tmp/opencode/lavender-yuv-build-check.json` dan
`/tmp/opencode/lavender-yuv-output-check.json`.

Rebuild ROM dapat memakai patch lokal ini. Warna foto dan FC watermark biasa masih
harus diuji setelah flash; kumpulkan log baru jika FC berlanjut.

## 2026-12-12 — Perbaikan pemilihan encoder JPEG untuk parallel processing

Log `lavender-camera-log.txt` dari pengguna berisi sembilan crash identik pada
`JpegEncoderThread`: `VirtualCameraReprocessor.openVTCamera` mencoba ID `-1`,
sedangkan kamera yang dilaporkan HAL hanya `[0, 1]`. Pada capture yang memiliki
log lengkap, postprocessor sudah menerima YUV lalu gagal ketika mulai encode JPEG.

`ReprocessorFactory.init(Context)` pada APK ini mengunci indeks enum ke `0`
(`VIRTUAL_CAMERA`) dan mengabaikan resource `preferred_image_reprocessor_type`.
Genrule baru pada `Android.bp` menjalankan `tools/patch_miuicamera_reprocessor.py`
untuk mengganti satu byte instruksi menjadi indeks `2` (`SOFTWARE_CODEC`).
Implementasi bawaan ini memakai `YuvImage.compressToJpeg` dan callback JPEG yang
sudah ada, sehingga hasil parallel tidak perlu membuka kamera virtual.

Patch memeriksa SHA-256 APK/DEX dan konteks instruksi, lalu memperbarui SHA-1 dan
Adler-32 DEX. Isi member ZIP lainnya dipertahankan. APK sumber dan checksum
provenance tetap asli; APK hasil genrule ditandatangani oleh import app dengan
sertifikat platform ROM. `tools/test_patch_miuicamera_reprocessor.py` memeriksa
batas perubahan instruksi, integritas DEX/ZIP, kesamaan payload lain dan penolakan
input yang tidak dikenal atau penimpaan APK sumber.

Lima pengujian host lolos. Build modul `MiuiCamera` berhasil (exit code `0`,
338,1 detik, 187 langkah). Disassembly APK output memastikan satu-satunya
perubahan factory adalah konstanta `0` menjadi `2`. CRC ZIP, kesamaan 11.680
member APK lainnya dan tanda tangan v3 lolos verifikasi. Bukti lokal tersedia
di `/tmp/opencode/lavender-reprocessor-build-check.json`, companion `.log`, dan
`/tmp/opencode/lavender-reprocessor-output-check.json`. Build ini menghasilkan
APK baru; ZIP ROM lengkap belum dikemas ulang pada tahap ini.

Parallel tetap opt-in. Encoder software dapat menambah waktu, CPU dan memori.
Kestabilan capture harus diverifikasi setelah flash dengan log
`reprocessorType = SOFTWARE_CODEC` dan hasil JPEG yang terbaca, termasuk pengulangan
capture serta pengaturan yang memicu crash sebelumnya.

## 2026-12-12 — Diagnosis crash setelah capture parallel

Pengguna mengonfirmasi parallel processing sudah menghasilkan foto pada lavender,
tetapi aplikasi kadang crash setelah jepret, termasuk saat foto berhasil tersimpan.
Belum tersedia stack trace/log perangkat untuk menetapkan penyebabnya.

Lingkungan pengembangan berada di server yang tidak terhubung ke HP. Panduan
menambahkan pengambilan ZIP laporan bug langsung melalui Opsi pengembang di HP,
lalu transfer file ke server untuk analisis. Perintah ADB dalam panduan hanya
berlaku pada komputer yang memang bisa berkomunikasi dengan HP.

`tools/collect_camera_diagnostics.sh` sekarang menerima `--record`: logcat semua
buffer direkam sejak sebelum reproduksi sampai Ctrl+C, lalu script menyimpan
buffer crash, exit-info paket kamera, laporan Java/native system-app di DropBox,
memori dan diagnostik kamera. Bukti crash dikumpulkan sebelum dump/probe loader.
Script tidak menghapus data/log atau force-stop kamera. Panduan dan status uji
pengguna dicatat di README dan PARALLEL_PROCESSING.md. Perubahan ini memperbaiki
pengumpulan bukti; belum merupakan perbaikan runtime untuk crash acak tersebut.

Validasi host: sintaks Bash dan whitespace lolos. Pengujian dengan ADB tiruan
memastikan mode snapshot menyimpan bukti crash lebih dahulu, kegagalan satu
perintah tidak menghentikan koleksi, direktori lama ditolak, dan Ctrl+C pada
shell maupun grup terminal mempertahankan log lalu mengambil laporan akhir
tanpa meninggalkan proses perekam. Perangkat offline dan argumen salah juga
ditangani. Pengujian ini memvalidasi pengumpul log, bukan kestabilan kamera.

## 2026-12-12 — Integrasi engine parallel ARM64

Perbaikan ini memasang dependensi yang sebelumnya hanya tersedia di folder
investigasi. `libmialgoengine.so` dan 20 library pendamping diimpor dari ArrowOS
Raphael revision `3fc6b089bb7c75aee10afc58107d6bddc18a88d3`.
Runtime `libc++_shared.so` dari APK Leica yang sudah ada dipakai kembali dan
dua aset bokeh donor ikut dipasang di `/vendor/etc/camera`.

- `parallel-processing.mk`: modul vendor ARM64 dengan pemeriksaan SONAME,
  DT_NEEDED dan simbol. Aturan Make dapat memakai `libgrallocutils` SDM660 dan
  memeriksa blob OpenCL/CDSP ARM64 yang dipasang oleh common tree.
- `Android.mk` / `config.mk`: memasukkan aturan dan paket khusus Leica lavender.
- `sepolicy/vendor/file_contexts`: label SP-HAL untuk `libmibokeh_855.so`.
- `.gitattributes`: LFS untuk dua aset bokeh, selain aturan `.so` yang sudah ada.
- `tools/import_parallel_blobs.py` / `parallel-processing-assets.sha256`:
  sumber pinned dan verifikasi checksum yang dapat diulang.
- `parallel-processing-fixups.sha256`: checksum lima library setelah melepas
  kebutuhan versi lama pada 19 simbol AHardwareBuffer/RPC yang sudah diekspor
  provider saat ini. Hanya entri `.gnu.version` berubah; kode algoritme, layout
  ELF, SONAME dan DT_NEEDED tetap identik. Pemeriksaan ELF tetap diaktifkan.
- `Android.bp` / `tools/leica_parallel_probe.cpp`: alat uji pemuatan engine dan
  ClearShot melalui jalur SP-HAL yang dipakai JNI, tanpa memproses frame.
- `tools/collect_camera_diagnostics.sh`: menambahkan hasil probe dan label/file
  dependensi parallel ke laporan ADB.

Switch parallel utama tetap opt-in untuk tes Photo belakang. Tidak ada perangkat
ADB terhubung untuk verifikasi capture. Portrait/front/night/ultra parallel,
MiVi2, dual-camera ClearShot dan tuning lavender masih memerlukan validasi.

Build modul berhasil (exit code `0`, 296,4 detik, 458 langkah) untuk semua
library impor, SNPE/runtime, overlay, probe, aset dan policy SELinux. Pemeriksaan
ELF, neverallow, konteks dan kompatibilitas Treble lolos. Verifikasi output
mencocokkan 25 checksum file terpasang dan label SP-HAL pada 29 library vendor
di rantai dependensi. Bukti lokal: `/tmp/opencode/lavender-parallel-build-check.json`,
`lavender-parallel-build-check.log` dan `lavender-parallel-output-check.json`.
Build ini belum menghasilkan ZIP ROM baru atau membuktikan hasil capture HP.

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

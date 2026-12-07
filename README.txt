Radiant Group HQM V2.9.24 RC32.3 | staging
Berbasis RC32.2. Menu Keamanan Akun memuat Email Auth personel khusus Administrator aktif. Untuk personel yang belum ditautkan, fungsi membuat identitas Auth baru tanpa mengubah atau menetapkan sandi. Untuk personel tertaut, perubahan email mempertahankan identitas Auth. Aktivasi personel dan pengaturan sandi dilakukan terpisah.
Logo PNG tersimpan di hqm_brand dan tersedia di halaman masuk. Batas sesi lokal 30 menit sejak interaksi terakhir. Refresh memulihkan menu di tab yang sama.
Deployment hanya untuk backend staging terisolasi dengan skema HQM RC32.2. Terapkan migrasi tambahan, deploy hqm-personnel-email dengan verifikasi user di dalam fungsi, dan isi staging-config.js dengan URL proyek staging dan publishable key. Kunci service role hanya dibaca di server.
Pengujian CI memakai stack Supabase sementara di runner dan identitas QA. tests/isolated-schema.sql hanya untuk CI dan bukan migrasi aplikasi.

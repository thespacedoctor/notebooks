
sqlite3 soxspipe.db "drop trigger delete_raw_frames;"
sqlite3 soxspipe.db "drop table raw_frames;"
sqlite3 soxspipe.db "VACUUM;"
ls -lrth soxspipe.db

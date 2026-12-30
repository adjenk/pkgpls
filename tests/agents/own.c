/* cc -shared -fPIC -nostdlib -o own.so own.c, see OWN in box.sh. A box has one user, and is thrown
   away: a change of owner succeeds and does nothing, and so does a wait for the disk. */
int chown(const char *path, unsigned owner, unsigned group) { return 0; }
int lchown(const char *path, unsigned owner, unsigned group) { return 0; }
int fchown(int file, unsigned owner, unsigned group) { return 0; }
int fchownat(int at, const char *path, unsigned owner, unsigned group, int flags) { return 0; }
int fsync(int file) { return 0; }
int fdatasync(int file) { return 0; }
int syncfs(int file) { return 0; }
int sync_file_range(int file, long from, long size, unsigned flags) { return 0; }
int msync(void *start, unsigned long size, int flags) { return 0; }
void sync(void) {}

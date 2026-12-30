/* cc -O1 -fno-builtin -shared -fPIC -nostdlib -o own.so own.c, see OWN in box.sh. A box has one user, and is thrown
   away: a change of owner succeeds and does nothing, and so does a wait for the disk. A process
   that becomes another user is told that it did, until it starts another program: the tests of IO::Async
   ask for it, and who ran them lost minutes to a failure that a real system does not have. */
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

typedef unsigned id;
#define SAME ((id)-1)
#define MOST 64
extern int *__errno_location(void);
static id user[3], group[3], groups[MOST]; /* real, effective, saved */
static int many = 1;

static int refused(void) { *__errno_location() = 1; return -1; } /* EPERM */
static int may(const id *of, id to) {
    return to == SAME || user[1] == 0 || to == of[0] || to == of[1] || to == of[2];
}
static int become(id *of, id real, id effective, id saved) {
    if (!may(of, real) || !may(of, effective) || !may(of, saved)) return refused();
    if (real != SAME) of[0] = real;
    if (effective != SAME) of[1] = effective;
    if (saved != SAME) of[2] = saved;
    return 0;
}
id getuid(void) { return user[0]; }
id geteuid(void) { return user[1]; }
id getgid(void) { return group[0]; }
id getegid(void) { return group[1]; }
int getresuid(id *r, id *e, id *s) { *r = user[0]; *e = user[1]; *s = user[2]; return 0; }
int getresgid(id *r, id *e, id *s) { *r = group[0]; *e = group[1]; *s = group[2]; return 0; }
int setresuid(id r, id e, id s) { return become(user, r, e, s); }
int setresgid(id r, id e, id s) { return become(group, r, e, s); }
int setreuid(id r, id e) { return become(user, r, e, r != SAME ? e : SAME); }
int setregid(id r, id e) { return become(group, r, e, r != SAME ? e : SAME); }
int seteuid(id e) { return become(user, SAME, e, SAME); }
int setegid(id e) { return become(group, SAME, e, SAME); }
int setuid(id u) { return user[1] == 0 ? become(user, u, u, u) : become(user, SAME, u, SAME); }
int setgid(id g) { return user[1] == 0 ? become(group, g, g, g) : become(group, SAME, g, SAME); }
int setgroups(unsigned long size, const id *list) {
    if (user[1] != 0 || size > MOST) return refused();
    for (many = 0; many < (int)size; many++) groups[many] = list[many];
    return 0;
}
int getgroups(int size, id *list) {
    if (size && size < many) { *__errno_location() = 22; return -1; } /* EINVAL */
    for (int i = 0; size && i < many; i++) list[i] = groups[i];
    return many;
}

/* The box has one user: a change of owner succeeds without changing anything. */
typedef unsigned int id; 
int chown(const char *p, id u, id g) { (void)p; (void)u; (void)g; return 0; }
int lchown(const char *p, id u, id g) { (void)p; (void)u; (void)g; return 0; }
int fchown(int f, id u, id g) { (void)f; (void)u; (void)g; return 0; }
int fchownat(int d, const char *p, id u, id g, int l) { (void)d; (void)p; (void)u; (void)g; (void)l; return 0; }

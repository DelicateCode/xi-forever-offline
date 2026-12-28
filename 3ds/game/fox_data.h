#pragma once

#include <stddef.h>

typedef int (*fox_progress)(void *ctx, const char *phase,
                            unsigned long long done, unsigned long long total);

/* Called on the download worker after psInit and socInit. Return zero from
 * progress to stop at a chunk boundary. The next call resumes automatically. */
int fox_data_install(fox_progress progress, void *ctx, char *err, size_t errn);
int fox_data_pending(void);

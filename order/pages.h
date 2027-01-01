// Ko'p oqimli dasturda har oqimning kichik xotirasi alohida 2 MB lik sahifaga tushadi: 64 oqim 130 MB band qiladi.
// Shu dastur uchun katta sahifalar o'chiriladi. Linux'dan boshqa tizimda bunday muammo yo'q.
#pragma once
#ifdef __linux__
#include <sys/prctl.h>
static inline void order_small_pages(void) { prctl(41 /* PR_SET_THP_DISABLE */, 1L, 0L, 0L, 0L); }
#else
static inline void order_small_pages(void) {}
#endif

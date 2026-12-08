#include <string.h>
#include <stdint.h>

typedef struct { uint32_t kind, value; } Mode;
/* Same acceptance rules as sourceQueryModes; writes only the invocation's copy. */
int route_modes(unsigned lens, const Mode *m, unsigned n, Mode *copy) {
  unsigned i, profile = 0, sensors = 0, sensor = 0;
  if (!m || n < 1 || n > 16 || ((uintptr_t)m & 3)) return 0;
  for (i = 0; i < n; i++) {
    if (m[i].kind == 3 && !profile) { profile = m[i].value; break; }
  }
  if (profile != 7 && profile != 8) return 0;
  if (lens == 2) {
    for (i = 0; i < n; i++) if (m[i].kind == 1) { sensors++; sensor = m[i].value; }
    return sensors == 1 && sensor == 1;
  }
  if (lens != 3) return lens == 1;
  if (n != 8) return 0;
  for (i = 0; i < n; i++) if (m[i].kind != i) return 0;
  if (m[0].value || m[2].value || (m[4].value != 0 && m[4].value != 7)) return 0;
  for (i = 5; i < n; i++) if (m[i].value) return 0;
  if (m[1].value != 1 && m[1].value != 8) return 0;
  memcpy(copy, m, n * sizeof(Mode));
  copy[1].value = m[1].value == 1 ? 4 : 15;
  return 1;
}

#ifndef CHECK
#include <gum/guminterceptor.h>
#include <glib.h>
typedef struct { void *source; unsigned lens; } Route;
typedef struct { void *target; Route *route; } Binding;
typedef struct {
  void *target; Route *route; unsigned count, name, selected, sample;
  Mode original[16], copy[8];
} Query;
typedef struct {
  GMutex mutex; unsigned binding_count, seen_count;
  Binding bindings[16]; Query seen[64];
  volatile gint calls, changed[3], skipped, nulls;
} State;
extern State state;
extern Route *resolve(void *target);
extern void observe(Query *query, void *result);
static int equal_modes(const Mode *a, const Mode *b, unsigned n) { unsigned i; for (i = 0; i < n; i++) if (a[i].kind != b[i].kind || a[i].value != b[i].value) return 0; return 1; }
static const char *names[] = {"cv122_ipe_v2", "cc15_ipe_v2", "gamma152_ipe_v2", "tdl13_ipe_v2", "ltm21_ipe_v2", "ltm21_ofe_v2", "tmc202_sw_v2", "gtm133_ofe_v2", "gamma152_ofe_v2"};
void init(void) { g_mutex_init(&state.mutex); }
static void increment(volatile gint *counter) { g_mutex_lock(&state.mutex); (*counter)++; g_mutex_unlock(&state.mutex); }
void on_enter(GumInvocationContext *ic) {
  Query *q = gum_invocation_context_get_listener_invocation_data(ic, sizeof(Query));
  const char *name = gum_invocation_context_get_nth_argument(ic, 1);
  Mode *m = gum_invocation_context_get_nth_argument(ic, 2);
  unsigned n = (uintptr_t)gum_invocation_context_get_nth_argument(ic, 3), i, profile = 0;
  Route *route = NULL;
  if (!q) return;
  q->selected = q->sample = 0;
  increment(&state.calls);
  if (!m || n < 1 || n > 16 || ((uintptr_t)m & 3)) return;
  for (i = 0; i < n; i++) if (m[i].kind == 3) { profile = m[i].value; break; }
  if (profile != 7 && profile != 8) return;
  for (i = 0; i < 9; i++) if (name && strcmp(name, names[i]) == 0) break;
  if (i == 9) return;
  q->name = i; q->count = n;
  q->target = gum_invocation_context_get_nth_argument(ic, 0);
  g_mutex_lock(&state.mutex);
  for (i = 0; i < state.binding_count; i++) if (state.bindings[i].target == q->target) { route = state.bindings[i].route; break; }
  g_mutex_unlock(&state.mutex);
  if (!route) {
    route = resolve(q->target);
    if (!route) return;
    g_mutex_lock(&state.mutex);
    for (i = 0; i < state.binding_count; i++) if (state.bindings[i].target == q->target) break;
    if (i == state.binding_count && i < 16) { state.bindings[i].target = q->target; state.bindings[i].route = route; state.binding_count++; }
    g_mutex_unlock(&state.mutex);
  }
  if (!route->source || !route_modes(route->lens, m, n, q->copy)) { increment(&state.skipped); return; }
  q->route = route; q->selected = 1;
  memcpy(q->original, m, n * sizeof(Mode));
  if (route->lens == 3) gum_invocation_context_replace_nth_argument(ic, 2, q->copy);
  gum_invocation_context_replace_nth_argument(ic, 0, route->source);
  increment(&state.changed[route->lens - 1]);
  g_mutex_lock(&state.mutex);
  for (i = 0; i < state.seen_count; i++) {
    Query *s = &state.seen[i];
    if (s->target == q->target && s->name == q->name && s->count == n && equal_modes(s->original, m, n)) break;
  }
  if (i == state.seen_count && i < 64) { state.seen[i] = *q; state.seen_count++; q->sample = 1; }
  g_mutex_unlock(&state.mutex);
}
void on_leave(GumInvocationContext *ic) {
  Query *q = gum_invocation_context_get_listener_invocation_data(ic, sizeof(Query));
  if (!q || !q->selected) return;
  void *result = gum_invocation_context_get_return_value(ic);
  if (!result) increment(&state.nulls);
  if (q->sample) observe(q, result);
}
unsigned state_size(void) { return sizeof(State); }
unsigned query_size(void) { return sizeof(Query); }
unsigned query_modes_offset(void) { return G_STRUCT_OFFSET(Query, original); }
unsigned counters(unsigned i) {
  unsigned result; g_mutex_lock(&state.mutex);
  if (i == 0) result = state.calls;
  else if (i < 4) result = state.changed[i - 1];
  else if (i == 4) result = state.skipped;
  else result = state.nulls;
  g_mutex_unlock(&state.mutex); return result;
}
#endif

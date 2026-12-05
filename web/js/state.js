/**
 * PLATODOOM Spec 005 — Lightweight Reactive Store
 */

export function createStore(initialState) {
  let state = { ...initialState };
  const listeners = new Set();

  function getState() {
    return state;
  }

  function setState(updater) {
    const patch = typeof updater === 'function' ? updater(state) : updater;
    if (!patch || typeof patch !== 'object') return state;
    const next = { ...state, ...patch };
    const prev = state;
    state = next;
    for (const fn of listeners) {
      try {
        fn(state, prev);
      } catch (err) {
        console.error('[platodoom:store] subscriber error:', err);
      }
    }
    return state;
  }

  function subscribe(fn) {
    listeners.add(fn);
    return () => listeners.delete(fn);
  }

  return { getState, setState, subscribe };
}

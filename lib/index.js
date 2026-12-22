/**
 * Host-side Cordis entry for dsh-scifig-studio (client-first web workbench plugin).
 * No external runtime dependencies; safe for offline installation in Bohrium Science Space / DSH.
 */
export const name = 'dsh-scifig-studio';

export function apply(_ctx) {
  // Browser UI half is served via exports["./client"] -> ./lib/client.js
}

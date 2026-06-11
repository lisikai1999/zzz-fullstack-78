<template>
  <div id="app-root">
    <nav class="top-nav">
      <h1>Mini Scheduler</h1>
      <router-link to="/">Dashboard</router-link>
      <router-link to="/events">Events</router-link>
    </nav>
    <router-view />
  </div>
</template>

<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: #0f1419; color: #e1e8ed; }
#app-root { min-height: 100vh; }
.top-nav { display: flex; align-items: center; gap: 24px; padding: 12px 24px; background: #1a2332; border-bottom: 1px solid #2d3748; }
.top-nav h1 { font-size: 18px; color: #4fc3f7; margin-right: auto; }
.top-nav a { color: #90caf9; text-decoration: none; font-size: 14px; }
.top-nav a.router-link-active { color: #4fc3f7; font-weight: 600; }
</style>

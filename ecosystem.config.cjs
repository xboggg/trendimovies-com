module.exports = {
  apps: [{
    name: 'trendimovies-astro',
    script: './dist/server/entry.mjs',
    cwd: '/var/www/trendimovies',
    env: {
      PORT: 3000,
      NODE_ENV: 'production'
    },
    instances: 1,
    exec_mode: 'fork',
    watch: false,
    // 900M (was 500M): measured 17 Dec 2026 - no leak, normal working size is ~470-500 MB, so 500M restarted it ~40x/day (502s each time)
    max_memory_restart: '900M',
    kill_timeout: 5000,
    wait_ready: false,
    max_restarts: 50,
    min_uptime: 5000,
    restart_delay: 3000
  }]
};

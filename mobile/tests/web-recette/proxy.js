// Caddy de recette : HTTPS (certificat auto-signé), application web Expo + Django sur le même hôte.
const https = require('https'), http = require('http'), fs = require('fs'), path = require('path');
const dist = path.resolve(process.env.DIST || 'dist-recette');
const tls = path.resolve(process.env.TLS_DIR || '.');
const types = { '.js': 'text/javascript', '.html': 'text/html', '.jpg': 'image/jpeg', '.png': 'image/png', '.ico': 'image/x-icon', '.json': 'application/json' };
const traiter = (req, res) => {
  const url = new URL(req.url, 'https://x');
  // « ?appli » : la même adresse que le site, ouverte par l'application (recette des liens profonds).
  if (url.searchParams.has('appli')) url.pathname = '/';
  const appli = url.pathname === '/' || url.pathname.startsWith('/_expo/') || url.pathname.startsWith('/assets/') || url.pathname === '/favicon.ico';
  if (appli) {
    const fichier = path.join(dist, url.pathname === '/' ? 'index.html' : decodeURIComponent(url.pathname));
    if (!fichier.startsWith(dist) || !fs.existsSync(fichier)) { res.writeHead(404); return res.end(); }
    res.writeHead(200, { 'Content-Type': types[path.extname(fichier)] || 'application/octet-stream' });
    return fs.createReadStream(fichier).pipe(res);
  }
  const amont = http.request({ host: '127.0.0.1', port: Number(process.env.ORIGINE_PORT || 8000), path: req.url, method: req.method,
    headers: { ...req.headers, 'x-forwarded-proto': 'https' } }, r => { res.writeHead(r.statusCode, r.headers); r.pipe(res); });
  amont.on('error', e => { console.log('amont :', req.method, req.url, e.message); if (!res.headersSent) res.writeHead(502); res.end(); });
  req.pipe(amont);
};
https.createServer({ key: fs.readFileSync(path.join(tls, 'tls.key')), cert: fs.readFileSync(path.join(tls, 'tls.crt')) }, traiter).listen(443, () => console.log('proxy prêt'));
// Django local écrit ses adresses d'images en http : sans ce port, la recette n'afficherait aucune photo.
http.createServer(traiter).listen(80);

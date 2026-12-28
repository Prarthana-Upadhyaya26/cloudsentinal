const express = require("express");
const Database = require("better-sqlite3");

function createApp() {
  const app = express();
  const db = new Database(":memory:");
  db.exec("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT)");
  db.prepare("INSERT INTO users (name) VALUES (?)").run("alice");

  app.get("/health", (_req, res) => res.json({ status: "ok" }));

  // Parameterized query: safe against SQL injection.
  app.get("/users", (req, res) => {
    const name = String(req.query.name || "");
    const rows = db.prepare("SELECT id, name FROM users WHERE name = ?").all(name);
    res.json(rows);
  });

  return { app, close: () => db.close() };
}

if (require.main === module) {
  const { app } = createApp();
  const port = process.env.PORT || 3000;
  app.listen(port, () => console.log(`secure-app listening on ${port}`));
}

module.exports = { createApp };

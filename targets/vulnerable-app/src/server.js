// INTENTIONALLY VULNERABLE: test fixture for CloudSentinel. Never deploy for real.
const express = require("express");
const config = require("./config");

function createApp() {
  const app = express();

  // Tiny stand-in for a SQL client (no native dependency, so the old base image builds anywhere).
  const db = {
    prepare(sql) {
      return { all: () => [{ id: 1, name: "alice", sql, region: config.region }] };
    },
  };

  app.get("/health", (_req, res) => res.json({ status: "ok" }));

  // VULNERABLE (experiment 1): SQL built by string concatenation.
  app.get("/users", (req, res) => {
    const rows = db.prepare("SELECT id, name FROM users WHERE name = '" + req.query.name + "'").all();
    res.json(rows);
  });

  return { app, close: () => {} };
}

if (require.main === module) {
  const { app } = createApp();
  const port = process.env.PORT || 3000;
  app.listen(port, () => console.log(`vulnerable-app listening on ${port}`));
}

module.exports = { createApp };

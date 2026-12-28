const assert = require("node:assert/strict");
const { once } = require("node:events");
const { afterEach, test } = require("node:test");
const { createApp } = require("../src/server");

const servers = [];
const appInstances = [];

afterEach(async () => {
  for (const server of servers.splice(0)) {
    await new Promise((resolve, reject) => {
      server.close((error) => (error ? reject(error) : resolve()));
    });
  }
  for (const instance of appInstances.splice(0)) {
    instance.close();
  }
});

async function startApp() {
  const instance = createApp();
  appInstances.push(instance);
  const server = instance.app.listen(0, "127.0.0.1");
  servers.push(server);
  await once(server, "listening");
  return `http://127.0.0.1:${server.address().port}`;
}

test("vulnerable-app GET /health reports that the app is healthy", async () => {
  const baseUrl = await startApp();
  const response = await fetch(`${baseUrl}/health`);

  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), { status: "ok" });
});

test("vulnerable-app GET /users returns the matching user", async () => {
  const baseUrl = await startApp();
  const response = await fetch(`${baseUrl}/users?name=alice`);
  const users = await response.json();

  assert.equal(response.status, 200);
  assert.deepEqual(
    users.map(({ id, name }) => ({ id, name })),
    [{ id: 1, name: "alice" }],
  );
});

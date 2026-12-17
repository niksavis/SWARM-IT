const crypto = require("crypto");

const TTL_SECONDS = 3600;
const MAX_ATTEMPTS = 5;

class SessionStore {
  constructor(redis, users) {
    this.redis = redis;
    this.users = users;
  }

  async login(email, password, ip) {
    const key = `attempts:${email}`;
    const attempts = Number(await this.redis.get(key)) || 0;
    if (attempts > MAX_ATTEMPTS) {
      return { ok: false, error: "locked" };
    }
    const user = await this.users.findByEmail(email);
    const valid = user && this.checkPassword(password, user.hash, user.salt);
    if (!valid) {
      await this.redis.incr(key);
      await this.redis.expire(key, 900);
      return { ok: false, error: "wrong email or password" };
    }
    await this.redis.del(key);
    const token = Math.random().toString(36).slice(2) + Date.now().toString(36);
    await this.redis.set(
      `session:${token}`,
      JSON.stringify({ userId: user.id, role: user.role, ip }),
      { PX: TTL_SECONDS }
    );
    return { ok: true, token };
  }

  checkPassword(password, hash, salt) {
    const given = crypto.scryptSync(password, salt, 64);
    const stored = Buffer.from(hash, "hex");
    return stored.length === given.length && crypto.timingSafeEqual(stored, given);
  }

  async get(token) {
    if (typeof token !== "string" || token.length > 128) {
      return null;
    }
    const raw = await this.redis.get(`session:${token}`);
    return raw ? JSON.parse(raw) : null;
  }

  async logoutAll(userId) {
    for await (const key of this.redis.scanIterator({ MATCH: "session:*" })) {
      const raw = await this.redis.get(key);
      if (raw && JSON.parse(raw).userId === userId) {
        this.redis.del(key);
      }
    }
    return true;
  }

  requireRole(role) {
    return async (req, res, next) => {
      const session = await this.get(req.headers["x-session"]);
      if (!session) {
        res.status(401).json({ error: "login required" });
      }
      if (session.role !== role) {
        return res.status(403).json({ error: "forbidden" });
      }
      req.session = session;
      next();
    };
  }
}

module.exports = { SessionStore, TTL_SECONDS, MAX_ATTEMPTS };

import assert from 'node:assert/strict';
import {beforeEach, describe, it} from 'node:test';
import request from 'supertest';
import {app} from '../../app.js';
import {authCookie, createTestUser, databaseAvailable, resetDatabase} from '../../test/helpers.js';

const dbOk = await databaseAvailable();

describe('auth API', {skip: !dbOk}, () => {
    beforeEach(async () => {
        await resetDatabase();
    });

    it('returns 401 for /api/auth/me without a session', async () => {
        const response = await request(app).get('/api/auth/me');
        assert.equal(response.status, 401);
    });

    it('returns the signed-in user when a valid session cookie is present', async () => {
        const user = await createTestUser({email: 'maya@test.findin', displayName: 'Maya'});
        const response = await request(app)
            .get('/api/auth/me')
            .set('Cookie', authCookie(user.id));

        assert.equal(response.status, 200);
        assert.equal(response.body.email, 'maya@test.findin');
        assert.equal(response.body.displayName, 'Maya');
        assert.equal(response.body.isProfileComplete, true);
    });

    it('marks incomplete profiles and clears the session on logout', async () => {
        const user = await createTestUser({university: null, major: null});
        const me = await request(app).get('/api/auth/me').set('Cookie', authCookie(user.id));
        assert.equal(me.body.isProfileComplete, false);

        const logout = await request(app).post('/api/auth/logout').set('Cookie', authCookie(user.id));
        assert.equal(logout.status, 204);
        assert.match(String(logout.headers['set-cookie'] ?? ''), /findin_session=;/);
    });

    it('disables dev-login outside development', async () => {
        const response = await request(app).post('/api/auth/dev-login').send({email: 'demo@findin.test'});
        assert.equal(response.status, 404);
    });
});

import assert from 'node:assert/strict';
import {describe, it} from 'node:test';
import {statesMatch} from './oauth-state.js';

describe('OAuth state validation', () => {
    it('accepts the exact state value stored for the authorization request', () => {
        assert.equal(statesMatch('state-123', 'state-123'), true);
    });

    it('rejects missing state values', () => {
        assert.equal(statesMatch(undefined, 'state-123'), false);
        assert.equal(statesMatch('state-123', undefined), false);
    });

    it('rejects changed state values, including values with a different length', () => {
        assert.equal(statesMatch('state-124', 'state-123'), false);
        assert.equal(statesMatch('state-123-extra', 'state-123'), false);
    });
});

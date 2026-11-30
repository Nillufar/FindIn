import assert from 'node:assert/strict';
import {describe, it} from 'node:test';
import {INVITATION_MESSAGE_MAX_LENGTH, inviteSchema, messageSchema} from './post-input.js';

describe('invitation input validation', () => {
    it('accepts and trims a message at the 500-character boundary', () => {
        const message = 'x'.repeat(INVITATION_MESSAGE_MAX_LENGTH);
        assert.equal(messageSchema.parse({message: `  ${message}  `}).message, message);
    });

    it('rejects a message longer than 500 characters', () => {
        assert.throws(() => messageSchema.parse({
            message: 'x'.repeat(INVITATION_MESSAGE_MAX_LENGTH + 1),
        }));
    });

    it('requires a valid user id when inviting a person', () => {
        assert.throws(() => inviteSchema.parse({userId: 'not-a-uuid', message: 'Hello'}));
    });
});

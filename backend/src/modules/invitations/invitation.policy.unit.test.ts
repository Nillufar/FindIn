import assert from 'node:assert/strict';
import {describe, it} from 'node:test';
import {HttpError} from '../../lib/http-error.js';
import {
    assertInvitationReopenable,
    assertPending,
    decisionToStatus,
    membershipTitleFor,
    responderIdFor,
    senderIdFor,
    shouldRecordMembership,
} from './invitation.policy.js';

describe('invitation.policy', () => {
    it('assigns responders correctly for REQUEST and INVITE', () => {
        assert.equal(responderIdFor({type: 'REQUEST', applicantId: 'applicant'}, 'owner'), 'owner');
        assert.equal(responderIdFor({type: 'INVITE', applicantId: 'applicant'}, 'owner'), 'applicant');
    });

    it('assigns senders correctly for REQUEST and INVITE', () => {
        assert.equal(
            senderIdFor({type: 'REQUEST', applicantId: 'applicant', inviterId: 'owner'}),
            'applicant',
        );
        assert.equal(
            senderIdFor({type: 'INVITE', applicantId: 'applicant', inviterId: 'owner'}),
            'owner',
        );
    });

    it('only allows pending invitations to change', () => {
        assert.doesNotThrow(() => assertPending('PENDING'));
        assert.throws(() => assertPending('ACCEPTED'), (error: unknown) => {
            assert.ok(error instanceof HttpError);
            assert.equal(error.statusCode, 409);
            return true;
        });
    });

    it('maps accept/decline decisions to statuses', () => {
        assert.equal(decisionToStatus('ACCEPT'), 'ACCEPTED');
        assert.equal(decisionToStatus('DECLINE'), 'DECLINED');
    });

    it('records membership only for accepted JOB/COLLAB with an organization', () => {
        assert.equal(
            shouldRecordMembership({kind: 'JOB', organizationId: 'org-1'}, 'ACCEPTED'),
            true,
        );
        assert.equal(
            shouldRecordMembership({kind: 'COLLABORATION', organizationId: 'org-1'}, 'ACCEPTED'),
            true,
        );
        assert.equal(
            shouldRecordMembership({kind: 'PROJECT', organizationId: 'org-1'}, 'ACCEPTED'),
            false,
        );
        assert.equal(
            shouldRecordMembership({kind: 'JOB', organizationId: null}, 'ACCEPTED'),
            false,
        );
        assert.equal(
            shouldRecordMembership({kind: 'JOB', organizationId: 'org-1'}, 'DECLINED'),
            false,
        );
    });

    it('builds membership titles for jobs and collaborations', () => {
        assert.equal(membershipTitleFor({kind: 'JOB', title: 'Marketing Intern'}), 'Marketing Intern');
        assert.equal(
            membershipTitleFor({kind: 'COLLABORATION', title: 'Hackathon'}),
            'Collaborator · Hackathon',
        );
    });

    it('blocks reopening accepted or pending invitations', () => {
        assert.doesNotThrow(() => assertInvitationReopenable(null));
        assert.doesNotThrow(() => assertInvitationReopenable({status: 'DECLINED', type: 'REQUEST'}));
        assert.throws(
            () => assertInvitationReopenable({status: 'ACCEPTED', type: 'REQUEST'}),
            (error: unknown) => error instanceof HttpError && error.statusCode === 409,
        );
        assert.throws(
            () => assertInvitationReopenable({status: 'PENDING', type: 'INVITE'}),
            (error: unknown) =>
                error instanceof HttpError
                && error.message.includes('invitation waiting'),
        );
    });
});

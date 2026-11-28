import type {InvitationStatus, InvitationType, PostKind} from '@findin/shared';
import {HttpError} from '../../lib/http-error.js';

/** Who must answer: post owner for REQUEST, invitee for INVITE. */
export function responderIdFor(
    invitation: {type: InvitationType; applicantId: string},
    projectOwnerId: string,
): string {
    return invitation.type === 'REQUEST' ? projectOwnerId : invitation.applicantId;
}

/** Who may withdraw: applicant for REQUEST, inviter for INVITE. */
export function senderIdFor(invitation: {
    type: InvitationType;
    applicantId: string;
    inviterId: string;
}): string {
    return invitation.type === 'REQUEST' ? invitation.applicantId : invitation.inviterId;
}

export function assertPending(status: InvitationStatus): void {
    if (status !== 'PENDING') throw new HttpError(409, 'This was already answered');
}

export function decisionToStatus(decision: 'ACCEPT' | 'DECLINE'): 'ACCEPTED' | 'DECLINED' {
    return decision === 'ACCEPT' ? 'ACCEPTED' : 'DECLINED';
}

/** JOB/COLLAB under an org write a membership on accept; PROJECT never does. */
export function shouldRecordMembership(
    project: {kind: PostKind; organizationId: string | null},
    status: InvitationStatus,
): boolean {
    return status === 'ACCEPTED' && Boolean(project.organizationId) && project.kind !== 'PROJECT';
}

export function membershipTitleFor(project: {kind: PostKind; title: string}): string {
    return project.kind === 'JOB' ? project.title : `Collaborator · ${project.title}`;
}

/** Reject reopen when already accepted or still pending. */
export function assertInvitationReopenable(
    existing: {status: InvitationStatus; type: InvitationType} | null,
): void {
    if (!existing) return;
    if (existing.status === 'ACCEPTED') throw new HttpError(409, 'Already part of this team');
    if (existing.status === 'PENDING') {
        throw new HttpError(
            409,
            existing.type === 'INVITE'
                ? 'There is already an invitation waiting for a reply'
                : 'There is already a request waiting for a reply',
        );
    }
}

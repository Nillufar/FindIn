import {Router} from 'express';
import {HttpError} from '../../lib/http-error.js';
import {prisma} from '../../lib/prisma.js';
import {invitationSelect, toInvitationView} from '../../lib/mappers.js';
import {asyncHandler, currentUserId, requireUser, routeParam} from '../../middleware/auth.js';
import {respondSchema} from '../posts/posts.schemas.js';
import {
    assertPending,
    decisionToStatus,
    membershipTitleFor,
    responderIdFor,
    senderIdFor,
    shouldRecordMembership,
} from './invitation.policy.js';

export const invitationsRouter = Router();

/**
 * Accept or decline. A REQUEST (someone asked to join) is answered by the post owner;
 * an INVITE (the owner asked someone) is answered by the invited person.
 *
 * Accepting a JOB or COLLABORATION that belongs to an organization also records the role
 * on the person's profile, e.g. "Marketing Intern at Bright Labs".
 */
invitationsRouter.post('/:invitationId/respond', requireUser, asyncHandler(async (request, response) => {
    const userId = currentUserId(request);
    const {decision} = respondSchema.parse(request.body);
    const invitation = await prisma.invitation.findUnique({
        where: {id: routeParam(request, 'invitationId')},
        include: {project: true},
    });
    if (!invitation) throw new HttpError(404, 'Request not found');

    if (responderIdFor(invitation, invitation.project.ownerId) !== userId) {
        throw new HttpError(403, 'Only the other side can answer this');
    }
    assertPending(invitation.status);

    const status = decisionToStatus(decision);
    const updated = await prisma.$transaction(async (tx) => {
        const row = await tx.invitation.update({
            where: {id: invitation.id},
            data: {status},
            select: invitationSelect,
        });

        const {project} = invitation;
        if (shouldRecordMembership(project, status)) {
            const alreadyRecorded = await tx.membership.findFirst({
                where: {userId: invitation.applicantId, sourcePostId: project.id},
            });
            if (!alreadyRecorded && project.organizationId) {
                await tx.membership.create({
                    data: {
                        userId: invitation.applicantId,
                        organizationId: project.organizationId,
                        title: membershipTitleFor(project),
                        sourcePostId: project.id,
                    },
                });
            }
        }
        return row;
    });

    response.json(toInvitationView(updated));
}));

/** Withdraw a request you sent, or an invitation you sent, while it is still pending. */
invitationsRouter.post('/:invitationId/cancel', requireUser, asyncHandler(async (request, response) => {
    const userId = currentUserId(request);
    const invitation = await prisma.invitation.findUnique({where: {id: routeParam(request, 'invitationId')}});
    if (!invitation) throw new HttpError(404, 'Request not found');
    if (senderIdFor(invitation) !== userId) throw new HttpError(403, 'Only the sender can withdraw this');
    assertPending(invitation.status);

    const row = await prisma.invitation.update({
        where: {id: invitation.id},
        data: {status: 'CANCELLED'},
        select: invitationSelect,
    });
    response.json(toInvitationView(row));
}));

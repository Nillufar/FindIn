import {z} from 'zod';

/** SRS constraint for the optional introduction attached to a request or invitation. */
export const INVITATION_MESSAGE_MAX_LENGTH = 500;

export const messageSchema = z.object({
    message: z.string().trim().max(INVITATION_MESSAGE_MAX_LENGTH).optional(),
});

export const inviteSchema = messageSchema.extend({userId: z.string().uuid()});

import {z} from 'zod';
import {POST_KINDS, SOURCE_TYPES, TIMELINE_CLASSES} from '@findin/shared';

export const postInputSchema = z.object({
    kind: z.enum(POST_KINDS),
    title: z.string().trim().min(3).max(120),
    description: z.string().trim().min(10).max(4000),
    fieldOfStudy: z.string().trim().min(1).max(120),
    minWeeklyHours: z.coerce.number().int().min(1).max(80),
    timeline: z.enum(TIMELINE_CLASSES),
    requiredSkills: z.array(z.string().max(48)).max(15).default([]),
    sourceType: z.union([z.literal(''), z.enum(SOURCE_TYPES)]).optional(),
    repositoryUrl: z.union([z.literal(''), z.string().trim().url().max(300)]).optional(),
    location: z.string().trim().max(120).optional(),
    compensation: z.string().trim().max(120).optional(),
    organizationId: z.string().uuid().optional().or(z.literal('')),
});

/** SRS constraint for the optional introduction attached to a request or invitation. */
export const INVITATION_MESSAGE_MAX_LENGTH = 500;

export const messageSchema = z.object({
    message: z.string().trim().max(INVITATION_MESSAGE_MAX_LENGTH).optional(),
});
export const inviteSchema = messageSchema.extend({userId: z.string().uuid()});
export const respondSchema = z.object({decision: z.enum(['ACCEPT', 'DECLINE'])});

import { z } from 'zod';

export const RegistrationSchema = z.object({
    email: z.string().email('Invalid email address'),
    password: z.string()
        .min(12, 'Password must be at least 12 characters')
        .regex(/[A-Z]/, 'Must contain uppercase letter')
        .regex(/[0-9]/, 'Must contain number')
        .regex(/[^A-Za-z0-9]/, 'Must contain special character (!@#$%^&*...)'),
    confirmPassword: z.string(),
    phone: z.string().regex(/^\+?[1-9]\d{1,14}$/, 'Invalid phone number (e.g., +380XXXXXXXXX)'),
    company: z.string().min(2).optional().or(z.literal('')),
}).refine((data) => data.password === data.confirmPassword, {
    message: "Passwords don't match",
    path: ["confirmPassword"],
});

export const LoginSchema = z.object({
    user_id: z.string()
        .min(1, 'User ID required')
        .max(128, 'User ID too long')
        .refine(val => val === val.trim(), 'No leading/trailing whitespace'),
    password: z.string().min(1, 'Password required').max(256),
});

export const TwoFAVerifySchema = z.object({
    code: z.string().length(6, 'Code must be 6 digits').regex(/^\d+$/, 'Code must be numeric'),
});

export const LicenseActivationSchema = z.object({
    licenseKey: z.string().regex(/^[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}$/, 'Invalid license key format'),
    hardwareFingerprint: z.string().length(64, 'Hardware fingerprint must be 64 characters'),
});

export const PasswordResetSchema = z.object({
    email: z.string().email('Invalid email address'),
});

export const PasswordChangeSchema = z.object({
    currentPassword: z.string().min(1, 'Current password required'),
    newPassword: z.string()
        .min(12, 'Password must be at least 12 characters')
        .regex(/[A-Z]/, 'Must contain uppercase letter')
        .regex(/[0-9]/, 'Must contain number')
        .regex(/[^A-Za-z0-9]/, 'Must contain special character'),
    confirmPassword: z.string(),
}).refine((data) => data.newPassword === data.confirmPassword, {
    message: "Passwords don't match",
    path: ["confirmPassword"],
});

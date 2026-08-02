'use client';

import apiClient from '@/lib/api-client';
import { CheckCircle, Loader2, Phone } from 'lucide-react';
import { useSearchParams } from 'next/navigation';
import { Suspense, useState } from 'react';
import { toast } from 'sonner';

function maskPhone(phone: string): string {
    if (phone.length < 5) return phone;
    return phone.slice(0, 3) + '****' + phone.slice(-3);
}

function VerifyEmailContent() {
    const searchParams = useSearchParams();
    const phone = searchParams.get('phone') ?? '';
    const [resending, setResending] = useState(false);
    const [cooldown, setCooldown] = useState(0);

    const handleResend = async () => {
        if (cooldown > 0 || resending) return;
        setResending(true);
        try {
            // send-verification requires JWT — user must log in first then verify phone
            // For the unauthenticated flow, we redirect to login with a hint.
            toast.info(
                'Please log in with your new account, then go to Settings → Verify Phone to request a new code.',
                { duration: 6000 }
            );
        } finally {
            setResending(false);
            // 60-second cooldown to prevent spam
            setCooldown(60);
            const timer = setInterval(() => {
                setCooldown(prev => {
                    if (prev <= 1) { clearInterval(timer); return 0; }
                    return prev - 1;
                });
            }, 1000);
        }
    };

    return (
        <div className="w-full max-w-md p-8 bg-white/95 dark:bg-zinc-900/95 backdrop-blur-sm rounded-xl shadow-2xl border border-zinc-200 dark:border-zinc-800">
            <div className="text-center mb-8">
                <div className="w-16 h-16 mx-auto mb-4 bg-green-100 dark:bg-green-900/30 rounded-full flex items-center justify-center">
                    <CheckCircle className="w-8 h-8 text-green-600" />
                </div>
                <h1 className="text-2xl font-bold mb-2">Account Created!</h1>
                <p className="text-zinc-600 dark:text-zinc-400">
                    Your account is ready. Phone verification is optional but recommended for added security.
                </p>
                {phone && (
                    <div className="mt-3 flex items-center justify-center gap-2 text-sm text-zinc-500">
                        <Phone className="w-4 h-4" />
                        <span>Phone on file: <strong>{maskPhone(phone)}</strong></span>
                    </div>
                )}
            </div>

            <div className="space-y-4">
                <div className="p-4 bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800 rounded-lg">
                    <p className="text-sm font-semibold text-blue-800 dark:text-blue-200 mb-2">
                        How to verify your phone:
                    </p>
                    <ol className="text-sm text-blue-700 dark:text-blue-300 space-y-1 list-decimal list-inside">
                        <li>Log in with your new account</li>
                        <li>Go to <strong>Settings → Phone Verification</strong></li>
                        <li>Click <strong>Send Code</strong> to receive an SMS</li>
                    </ol>
                </div>

                <button
                    onClick={handleResend}
                    disabled={resending || cooldown > 0}
                    className="w-full py-3 px-4 bg-gradient-to-r from-blue-600 to-purple-600 hover:from-blue-700 hover:to-purple-700 disabled:opacity-60 text-white font-semibold rounded-lg transition-all flex items-center justify-center gap-2"
                >
                    {resending && <Loader2 className="w-4 h-4 animate-spin" />}
                    {cooldown > 0 ? `Resend available in ${cooldown}s` : 'How to resend verification'}
                </button>

                <div className="text-center">
                    <a
                        href="/login"
                        className="text-blue-600 hover:underline font-semibold text-sm"
                    >
                        Continue to Login →
                    </a>
                </div>
            </div>
        </div>
    );
}

export default function VerifyEmailPage() {
    return (
        <Suspense>
            <VerifyEmailContent />
        </Suspense>
    );
}

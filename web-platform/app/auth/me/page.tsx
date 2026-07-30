"use client";

import apiClient from '@/lib/api-client';
import { useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';
import { toast } from 'sonner';

export default function AuthMePage() {
  const router = useRouter();
  const [user, setUser] = useState<any>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fetchUser = async () => {
      try {
        setIsLoading(true);
        setError(null);
        const response = await apiClient.get('/auth/me');
        setUser(response.data);
      } catch (err: any) {
        if (err.response?.status === 401 || err.response?.status === 403) {
          toast.error('Session expired. Redirecting to login...');
          setTimeout(() => router.push('/login'), 1500);
        } else {
          setError('Failed to load user profile. Please try again.');
          toast.error('Failed to load profile');
        }
      } finally {
        setIsLoading(false);
      }
    };

    fetchUser();
  }, [router]);

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-screen p-4">
        <div className="text-lg font-medium text-zinc-600 dark:text-zinc-400">Loading profile...</div>
        <div className="mt-4 w-8 h-8 border-4 border-blue-500 border-t-transparent rounded-full animate-spin"></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex flex-col items-center justify-center min-h-screen p-4">
        <div className="text-red-500 text-lg font-medium">{error}</div>
        <button 
          onClick={() => window.location.reload()} 
          className="mt-4 px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700 transition"
        >
          Retry
        </button>
      </div>
    );
  }

  return (
    <div className="max-w-2xl mx-auto p-6 bg-white/95 dark:bg-zinc-900/95 backdrop-blur-sm rounded-xl shadow-lg border border-zinc-200 dark:border-zinc-800">
      <h1 className="text-3xl font-bold text-zinc-800 dark:text-zinc-100 mb-6">Your Profile</h1>
      
      {user ? (
        <div className="space-y-4">
          <div>
            <h2 className="text-lg font-semibold text-zinc-700 dark:text-zinc-300">Account Info</h2>
            <div className="mt-2 grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="p-4 bg-zinc-50 dark:bg-zinc-800/50 rounded-lg">
                <p className="text-sm text-zinc-500 dark:text-zinc-400">User ID</p>
                <p className="font-mono mt-1">{user.user_id}</p>
              </div>
              <div className="p-4 bg-zinc-50 dark:bg-zinc-800/50 rounded-lg">
                <p className="text-sm text-zinc-500 dark:text-zinc-400">Email</p>
                <p className="font-mono mt-1">{user.email || '—'}</p>
              </div>
              <div className="p-4 bg-zinc-50 dark:bg-zinc-800/50 rounded-lg">
                <p className="text-sm text-zinc-500 dark:text-zinc-400">Roles</p>
                <p className="mt-1">
                  {user.roles?.length 
                    ? user.roles.join(', ') 
                    : '—'}
                </p>
              </div>
              <div className="p-4 bg-zinc-50 dark:bg-zinc-800/50 rounded-lg">
                <p className="text-sm text-zinc-500 dark:text-zinc-400">Last Login</p>
                <p className="font-mono mt-1">
                  {user.last_login_at 
                    ? new Date(user.last_login_at).toLocaleString() 
                    : 'Never'}
                </p>
              </div>
            </div>
          </div>

          <div className="pt-4 border-t border-zinc-200 dark:border-zinc-800">
            <h2 className="text-lg font-semibold text-zinc-700 dark:text-zinc-300 mb-2">Security</h2>
            <div className="flex flex-wrap gap-2">
              <span className="px-3 py-1 bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-300 rounded-full text-sm">
                HttpOnly Cookies ✅
              </span>
              <span className="px-3 py-1 bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-300 rounded-full text-sm">
                CSRF Protected ✅
              </span>
              <span className="px-3 py-1 bg-purple-100 text-purple-800 dark:bg-purple-900/30 dark:text-purple-300 rounded-full text-sm">
                Composite Rate Limit ✅
              </span>
            </div>
          </div>
        </div>
      ) : (
        <div className="text-center py-12">
          <p className="text-zinc-600 dark:text-zinc-400">No user data available.</p>
        </div>
      )}
    </div>
  );
}
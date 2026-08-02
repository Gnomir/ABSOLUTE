import apiClient from '../api-client';

export type PublicPlan = 'starter' | 'professional' | 'enterprise';

export interface SubscribeRequest {
    plan: PublicPlan;
    billing_cycle: 'monthly' | 'annual';
    success_url: string;
    cancel_url: string;
}

export interface CheckoutSession {
    checkout_url: string;
    session_id: string;
    plan: string;
    amount: number;
}

export interface UpgradeRequest {
    new_plan: PublicPlan;
    billing_cycle?: 'monthly' | 'annual';
}

export interface CancelSubscriptionResponse {
    message: string;
    subscription_id: string;
    cancel_at: string;
    access_until: string;
}

export interface SubscriptionStatus {
    subscription_id: string;
    plan: string;
    status: 'active' | 'cancelled' | 'past_due' | 'trialing';
    billing_cycle: 'monthly' | 'annual';
    current_period_start: string;
    current_period_end: string;
    cancel_at_period_end: boolean;
    qubit_limit: number;
    session_limit: number;
    amount: number;
    currency: string;
}

export interface InvoiceItem {
    invoice_id: string;
    amount: number;
    currency: string;
    status: 'paid' | 'pending' | 'failed' | 'void';
    created_at: string;
    pdf_url?: string;
}

export interface PlanDetails {
    plan: string;
    price_monthly: number;
    price_annual: number;
    // Dual-engine limits
    rust_native_limit: number;   // always 1,023 — Rust Native hardware max
    wasm_limit: number;          // WASM Log-Tensor ceiling per plan
    qubit_limit: number;         // = wasm_limit (legacy compat)
    session_limit: number;
    module_limit: number;
    billing_cycles: string[];
    trial_days: number;          // free trial period in days
}

export interface PlansResponse {
    plans: PlanDetails[];
    trial_days: number;
}

export class BillingService {
    /**
     * Create Stripe Checkout session for new subscription
     */
    static async subscribe(data: SubscribeRequest): Promise<CheckoutSession> {
        const response = await apiClient.post('billing/subscribe', data);
        return response.data;
    }

    /**
     * Upgrade or downgrade subscription plan
     */
    static async upgradeSubscription(
        data: UpgradeRequest
    ): Promise<CheckoutSession> {
        const response = await apiClient.post('billing/upgrade', data);
        return response.data;
    }

    /**
     * Cancel subscription at end of billing period
     */
    static async cancelSubscription(): Promise<CancelSubscriptionResponse> {
        const response = await apiClient.post('billing/cancel');
        return response.data;
    }

    /**
     * Get current subscription details
     */
    static async getSubscription(): Promise<SubscriptionStatus> {
        const response = await apiClient.get('billing/subscription');
        return response.data;
    }

    /**
     * Get user's invoice history
     */
    static async getInvoices(): Promise<InvoiceItem[]> {
        const response = await apiClient.get('billing/invoices');
        return response.data;
    }

    /**
     * Get available subscription plans with pricing
     */
    static async getPlans(): Promise<PlansResponse> {
        const response = await apiClient.get('billing/plans');
        return response.data;
    }
}

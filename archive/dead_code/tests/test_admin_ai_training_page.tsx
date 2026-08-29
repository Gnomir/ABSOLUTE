import AIAdminDashboard from '@/web-platform/app/(dashboard)/admin/ai-training/page';
import { configureStore } from '@reduxjs/toolkit';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { Provider } from 'react-redux';
import { BrowserRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

// Mock API client
vi.mock('@/lib/api-client', () => ({
    default: {
        get: vi.fn(),
    },
}));

// Mock icons
vi.mock('lucide-react', () => ({
    Activity: vi.fn(),
    AlertCircle: vi.fn(),
    BarChart3: vi.fn(),
    Brain: vi.fn(),
    CheckCircle: vi.fn(),
    Clock: vi.fn(),
    Cpu: vi.fn(),
    DollarSign: vi.fn(),
    Leaf: vi.fn(),
    Loader2: vi.fn(),
    RefreshCw: vi.fn(),
    Search: vi.fn(),
    Server: vi.fn(),
    Settings: vi.fn(),
    TrendingDown: vi.fn(),
    TrendingUp: vi.fn(),
    Zap: vi.fn(),
}));

// Create test store
const store = configureStore({
    reducer: {},
});

// Create test query client
const queryClient = new QueryClient({
    defaultOptions: {
        queries: {
            retry: false,
            suspense: false,
        },
    },
});

// Test component wrapper
const TestWrapper = ({ children }: { children: React.ReactNode }) => (
    <Provider store={store}>
        <QueryClientProvider client={queryClient}>
            <BrowserRouter>{children}</BrowserRouter>
        </QueryClientProvider>
    </Provider>
);

describe('AIAdminDashboard - JobsTab Component', () => {
    beforeEach(() => {
        vi.clearAllMocks();
    });

    it('renders JobsTab with all filter controls', async () => {
        // Mock API response
        const mockJobs = [
            {
                id: 1,
                task_type: 'weight_optimization',
                model_name: 'BERT-27q',
                parameters: 1000000000,
                qubits: 27,
                engine_type: 'vita',
                amplitude: 0.95,
                iterations: 100,
                execution_time_ms: 12.4,
                energy_multiplier: 0.000026,
                cost_saved_usd: 1234.56,
                created_at: '2026-04-21T10:30:00',
            },
        ];

        vi.mocked(apiClient.get).mockResolvedValue({
            data: {
                success: true,
                count: 1,
                total_count: 1,
                jobs: mockJobs,
            },
        });

        render(<AIAdminDashboard />, { wrapper: TestWrapper });

        // Wait for loading to complete
        await waitFor(() => {
            expect(screen.getByText('Job Management')).toBeInTheDocument();
        });

        // Check that all filter controls are rendered
        expect(screen.getByPlaceholderText('Search jobs...')).toBeInTheDocument();
        expect(screen.getByRole('combobox', { name: /all types/i })).toBeInTheDocument();
        expect(screen.getByRole('combobox', { name: /all statuses/i })).toBeInTheDocument();
        expect(screen.getByPlaceholderText('Filter by model name...')).toBeInTheDocument();
        expect(screen.getByPlaceholderText('Min params')).toBeInTheDocument();
        expect(screen.getByPlaceholderText('Max params')).toBeInTheDocument();
        expect(screen.getByPlaceholderText('Min qubits')).toBeInTheDocument();
        expect(screen.getByPlaceholderText('Max qubits')).toBeInTheDocument();
        expect(screen.getByPlaceholderText('Min amp')).toBeInTheDocument();
        expect(screen.getByPlaceholderText('Max amp')).toBeInTheDocument();
        expect(screen.getByPlaceholderText('Min iter')).toBeInTheDocument();
        expect(screen.getByPlaceholderText('Max iter')).toBeInTheDocument();
        expect(screen.getByRole('combobox', { name: /all priorities/i })).toBeInTheDocument();
        expect(screen.getByRole('combobox', { name: /newest first/i })).toBeInTheDocument();
    });

    it('handles numeric input validation correctly', async () => {
        vi.mocked(apiClient.get).mockResolvedValue({
            data: {
                success: true,
                count: 0,
                total_count: 0,
                jobs: [],
            },
        });

        render(<AIAdminDashboard />, { wrapper: TestWrapper });

        // Get numeric inputs
        const minParamsInput = screen.getByPlaceholderText('Min params');
        const maxParamsInput = screen.getByPlaceholderText('Max params');
        const minAmplitudeInput = screen.getByPlaceholderText('Min amp');
        const maxAmplitudeInput = screen.getByPlaceholderText('Max amp');
        const minIterationsInput = screen.getByPlaceholderText('Min iter');
        const maxIterationsInput = screen.getByPlaceholderText('Max iter');

        // Test integer-only inputs
        fireEvent.change(minParamsInput, { target: { value: '123' } });
        expect(minParamsInput).toHaveValue('123');

        fireEvent.change(minParamsInput, { target: { value: '123.45' } });
        expect(minParamsInput).toHaveValue('123'); // Should reject decimal

        // Test amplitude inputs (allow decimals)
        fireEvent.change(minAmplitudeInput, { target: { value: '0.5' } });
        expect(minAmplitudeInput).toHaveValue('0.5');

        fireEvent.change(minAmplitudeInput, { target: { value: '0.55' } });
        expect(minAmplitudeInput).toHaveValue('0.55');

        // Test iteration inputs (integers only)
        fireEvent.change(minIterationsInput, { target: { value: '100' } });
        expect(minIterationsInput).toHaveValue('100');

        fireEvent.change(minIterationsInput, { target: { value: '100.5' } });
        expect(minIterationsInput).toHaveValue('100');
    });

    it('builds correct API parameters for all filters', async () => {
        vi.mocked(apiClient.get).mockResolvedValue({
            data: {
                success: true,
                count: 0,
                total_count: 0,
                jobs: [],
            },
        });

        render(<AIAdminDashboard />, { wrapper: TestWrapper });

        // Simulate setting various filters
        const minParamsInput = screen.getByPlaceholderText('Min params');
        const maxParamsInput = screen.getByPlaceholderText('Max params');
        const minAmplitudeInput = screen.getByPlaceholderText('Min amp');
        const maxAmplitudeInput = screen.getByPlaceholderText('Max amp');
        const minIterationsInput = screen.getByPlaceholderText('Min iter');
        const maxIterationsInput = screen.getByPlaceholderText('Max iter');
        const statusSelect = screen.getByRole('combobox', { name: /all statuses/i });
        const prioritySelect = screen.getByRole('combobox', { name: /all priorities/i });
        const startDateInput = screen.getByLabelText(/start date/i);
        const endDateInput = screen.getByLabelText(/end date/i);

        // Set filters
        fireEvent.change(minParamsInput, { target: { value: '1000000000' } });
        fireEvent.change(maxParamsInput, { target: { value: '10000000000' } });
        fireEvent.change(minAmplitudeInput, { target: { value: '0.5' } });
        fireEvent.change(maxAmplitudeInput, { target: { value: '0.99' } });
        fireEvent.change(minIterationsInput, { target: { value: '50' } });
        fireEvent.change(maxIterationsInput, { target: { value: '200' } });
        fireEvent.change(statusSelect, { target: { value: 'completed' } });
        fireEvent.change(prioritySelect, { target: { value: 'high' } });
        fireEvent.change(startDateInput, { target: { value: '2026-04-01' } });
        fireEvent.change(endDateInput, { target: { value: '2026-04-30' } });

        // Trigger refresh
        const refreshButton = screen.getByRole('button', { name: /refresh/i });
        fireEvent.click(refreshButton);

        // Wait for API call
        await waitFor(() => {
            expect(apiClient.get).toHaveBeenCalledWith('/api/v1/admin/ai/recent-jobs', {
                params: {
                    limit: '20',
                    offset: '0',
                    min_parameters: '1000000000',
                    max_parameters: '10000000000',
                    min_amplitude: '0.5',
                    max_amplitude: '0.99',
                    min_iterations: '50',
                    max_iterations: '200',
                    status: 'completed',
                    priority: 'high',
                    start_date: '2026-04-01',
                    end_date: '2026-04-30',
                    sort_field: 'created_at',
                    sort_direction: 'desc',
                },
            });
        });
    });

    it('handles invalid date inputs gracefully', async () => {
        vi.mocked(apiClient.get).mockResolvedValue({
            data: {
                success: true,
                count: 0,
                total_count: 0,
                jobs: [],
            },
        });

        render(<AIAdminDashboard />, { wrapper: TestWrapper });

        const startDateInput = screen.getByLabelText(/start date/i);
        const endDateInput = screen.getByLabelText(/end date/i);

        // Test invalid dates
        fireEvent.change(startDateInput, { target: { value: 'invalid-date' } });
        fireEvent.change(endDateInput, { target: { value: '2026-04-30' } });

        // Trigger refresh
        const refreshButton = screen.getByRole('button', { name: /refresh/i });
        fireEvent.click(refreshButton);

        // Should not include invalid date in params
        await waitFor(() => {
            expect(apiClient.get).toHaveBeenCalledWith('/api/v1/admin/ai/recent-jobs', {
                params: expect.objectContaining({
                    end_date: '2026-04-30',
                }),
            });
            // Should not include start_date since it's invalid
            expect(apiClient.get).not.toHaveBeenCalledWith('/api/v1/admin/ai/recent-jobs', {
                params: expect.objectContaining({
                    start_date: 'invalid-date',
                }),
            });
        });
    });

    it('handles empty and null values correctly', async () => {
        vi.mocked(apiClient.get).mockResolvedValue({
            data: {
                success: true,
                count: 0,
                total_count: 0,
                jobs: [],
            },
        });

        render(<AIAdminDashboard />, { wrapper: TestWrapper });

        const minParamsInput = screen.getByPlaceholderText('Min params');
        const maxParamsInput = screen.getByPlaceholderText('Max params');

        // Test empty values
        fireEvent.change(minParamsInput, { target: { value: '' } });
        fireEvent.change(maxParamsInput, { target: { value: '' } });

        // Trigger refresh
        const refreshButton = screen.getByRole('button', { name: /refresh/i });
        fireEvent.click(refreshButton);

        // Should not include empty parameters in API call
        await waitFor(() => {
            expect(apiClient.get).toHaveBeenCalledWith('/api/v1/admin/ai/recent-jobs', {
                params: expect.not.objectContaining({
                    min_parameters: '',
                    max_parameters: '',
                }),
            });
        });
    });

    it('handles pagination correctly', async () => {
        vi.mocked(apiClient.get).mockResolvedValue({
            data: {
                success: true,
                count: 20,
                total_count: 100,
                jobs: Array(20).fill(null).map((_, i) => ({
                    id: i + 1,
                    task_type: 'weight_optimization',
                    model_name: `Model-${i + 1}`,
                    parameters: 1000000000,
                    qubits: 27,
                    engine_type: 'vita',
                    amplitude: 0.95,
                    iterations: 100,
                    execution_time_ms: 12.4,
                    energy_multiplier: 0.000026,
                    cost_saved_usd: 1234.56,
                    created_at: '2026-04-21T10:30:00',
                })),
            },
        });

        render(<AIAdminDashboard />, { wrapper: TestWrapper });

        // Wait for initial load
        await waitFor(() => {
            expect(screen.getByText('Showing 20 of 100 jobs')).toBeInTheDocument();
        });

        // Click next page
        const nextPageButton = screen.getByRole('button', { name: /next/i });
        fireEvent.click(nextPageButton);

        // Should make API call with correct offset
        await waitFor(() => {
            expect(apiClient.get).toHaveBeenCalledWith('/api/v1/admin/ai/recent-jobs', {
                params: expect.objectContaining({
                    offset: '20',
                }),
            });
        });
    });

    it('handles API errors gracefully', async () => {
        vi.mocked(apiClient.get).mockRejectedValue(new Error('Network error'));

        render(<AIAdminDashboard />, { wrapper: TestWrapper });

        // Wait for error handling
        await waitFor(() => {
            expect(screen.queryByText('Failed to fetch jobs:')).toBeInTheDocument();
        });
    });
});

// Additional tests for TypeScript type safety would require checking the compiled JS
// These would be handled by TypeScript compiler checks rather than runtime tests

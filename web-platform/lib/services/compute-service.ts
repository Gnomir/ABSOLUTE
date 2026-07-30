import apiClient from '../api-client';

export interface JobRequest {
    problem_type: string;
    qubit_count: number;
    algorithm_params?: Record<string, any>;
    performance_priority?: 'speed' | 'accuracy' | 'balanced';
    target?: number;
}

export interface JobResponse {
    job_id: string;
    status: string;
    engine_used: string;
    qubit_count: number;
    estimated_time_ms: number;
    created_at: string;
}

export interface JobStatus {
    job_id: string;
    status: 'queued' | 'running' | 'completed' | 'failed' | 'cancelled';
    problem_type: string;
    qubit_count: number;
    engine_used?: string;
    progress: number;
    results?: {
        probability: number;
        x_amplitude: number;
        y_amplitude: number;
    };
    execution_time_ms?: number;
    ops_per_sec?: number;
    error_message?: string;
    created_at: string;
    started_at?: string;
    completed_at?: string;
}

export interface EngineStatus {
    engine_name: string;
    status: 'online' | 'offline' | 'degraded';
    qubit_range: string;
    peak_ops_sec: number;
    current_load: number;
    description: string;
}

export interface BenchmarkRequest {
    qubit_count: number;
    iterations?: number;
}

export interface BenchmarkResponse {
    engine_used: string;
    qubit_count: number;
    iterations: number;
    total_time_ms: number;
    ops_per_sec: number;
    variance: number;
    deterministic: boolean;
}

export class ComputeService {
    /**
     * Create new computation job
     */
    static async createJob(data: JobRequest): Promise<JobResponse> {
        const response = await apiClient.post('compute/jobs', data);
        return response.data;
    }

    /**
     * List user's computation jobs
     */
    static async getJobs(params?: {
        limit?: number;
        offset?: number;
        status_filter?: string;
    }): Promise<JobStatus[]> {
        const response = await apiClient.get('compute/jobs', {
            params: {
                limit: params?.limit || 50,
                offset: params?.offset || 0,
                status_filter: params?.status_filter,
            },
        });
        return response.data;
    }

    /**
     * Get detailed job information
     */
    static async getJobStatus(jobId: string): Promise<JobStatus> {
        const response = await apiClient.get(`/compute/jobs/${jobId}`);
        return response.data;
    }

    /**
     * Cancel a running or queued job
     */
    static async cancelJob(jobId: string): Promise<{
        message: string;
        job_id: string;
        status: string;
    }> {
        const response = await apiClient.post(
            `/compute/jobs/${jobId}/cancel`
        );
        return response.data;
    }

    /**
     * Get status of all computation engines
     */
    static async getEngineStatus(): Promise<EngineStatus[]> {
        const response = await apiClient.get('compute/engines/status');
        return response.data;
    }

    /**
     * Run performance benchmark
     */
    static async runBenchmark(
        params: BenchmarkRequest
    ): Promise<BenchmarkResponse> {
        const response = await apiClient.post('compute/benchmark', {
            qubit_count: params.qubit_count,
            iterations: params.iterations || 1000,
        });
        return response.data;
    }
}

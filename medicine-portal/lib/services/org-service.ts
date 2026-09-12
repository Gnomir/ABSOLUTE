import apiClient from '../api-client';

// K-227 (02.09.2026, backend: api/routes/organizations.py + api/utils/
// org_manager.py) — Team/Organization accounts, live since before this
// session but with zero UI in either frontend until now. Shared credits +
// shared compound library for teams (e.g. university labs) — an org is
// just another account under the `org:{id}` convention, so it reuses the
// existing credit/library systems without any changes to them.

export interface OrgSummary {
    id: string;
    name: string;
    owner_user_id: string;
    role: string;
    created_at: string | null;
}

export interface OrgMember {
    user_id: string;
    role: string;
    joined_at: string | null;
}

export interface OrgDetail {
    id: string;
    name: string;
    owner_user_id: string;
    created_at: string | null;
    your_role: string;
    members: OrgMember[];
}

export class OrgService {
    static async listMine(): Promise<OrgSummary[]> {
        const res = await apiClient.get('org/mine');
        return res.data.organizations;
    }

    static async create(name: string): Promise<OrgSummary> {
        const res = await apiClient.post('org', { name });
        return res.data;
    }

    static async getDetail(orgId: string): Promise<OrgDetail> {
        const res = await apiClient.get(`org/${orgId}`);
        return res.data;
    }

    static async addMember(orgId: string, email: string): Promise<OrgMember> {
        const res = await apiClient.post(`org/${orgId}/members`, { email });
        return res.data;
    }

    static async removeMember(orgId: string, email: string): Promise<void> {
        await apiClient.delete(`org/${orgId}/members/${encodeURIComponent(email)}`);
    }

    static async getCredits(orgId: string): Promise<number> {
        const res = await apiClient.get(`org/${orgId}/credits`);
        return res.data.balance;
    }
}

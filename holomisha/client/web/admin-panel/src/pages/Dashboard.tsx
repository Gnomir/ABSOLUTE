import React from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '../components/Card';
import { ActivityFeed } from '../components/ActivityFeed';
import { SystemStatus } from '../components/SystemStatus';
import { QuickStats } from '../components/QuickStats';

export const Dashboard: React.FC = () => {
  return (
    <div className="dashboard">
      <h1>Admin Dashboard</h1>
      
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-6">
        <QuickStats />
      </div>
      
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2">
          <Card>
            <CardHeader>
              <CardTitle>System Status</CardTitle>
            </CardHeader>
            <CardContent>
              <SystemStatus />
            </CardContent>
          </Card>
        </div>
        <div>
          <Card>
            <CardHeader>
              <CardTitle>Recent Activity</CardTitle>
            </CardHeader>
            <CardContent>
              <ActivityFeed />
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
};
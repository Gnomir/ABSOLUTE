import React from 'react';

interface ActivityItem {
  id: string;
  user: string;
  action: string;
  timestamp: string;
  details?: string;
}

export const ActivityFeed: React.FC = () => {
  const activities: ActivityItem[] = [
    {
      id: '1',
      user: 'admin',
      action: 'User logged in',
      timestamp: '2023-01-15 10:30:15',
    },
    {
      id: '2',
      user: 'user1',
      action: 'Project created',
      timestamp: '2023-01-15 09:45:22',
      details: 'Created new project: Quantum Verifier'
    },
    {
      id: '3',
      user: 'admin',
      action: 'Configuration updated',
      timestamp: '2023-01-15 08:20:10',
      details: 'Updated max agents to 150'
    },
    {
      id: '4',
      user: 'system',
      action: 'Backup completed',
      timestamp: '2023-01-15 06:00:05',
    }
  ];

  return (
    <div className="activity-feed">
      <ul>
        {activities.map(activity => (
          <li key={activity.id} className="activity-item">
            <div className="activity-header">
              <strong>{activity.user}</strong> {activity.action}
            </div>
            <div className="activity-details">
              <small>{activity.timestamp}</small>
              {activity.details && <p>{activity.details}</p>}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
};
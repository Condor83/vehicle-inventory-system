import { StatCard } from '@/components/StatCard';
import { Card } from '@/components/ui/card';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, PieChart, Pie, Cell, LineChart, Line } from 'recharts';
import { Car, Building2, MapPin, TrendingUp } from 'lucide-react';

const inventoryByModel = [
  { name: 'Model S', count: 145 },
  { name: 'Model 3', count: 234 },
  { name: 'Model X', count: 98 },
  { name: 'Model Y', count: 187 },
  { name: 'Cybertruck', count: 56 },
];

const inventoryByDealer = [
  { name: 'AutoMax West', count: 178 },
  { name: 'Premier Motors', count: 156 },
  { name: 'Elite Auto', count: 143 },
  { name: 'City Cars', count: 121 },
  { name: 'Valley Motors', count: 122 },
];

const statusData = [
  { name: 'In Production', value: 245, color: 'hsl(var(--accent))' },
  { name: 'In Transit', value: 187, color: 'hsl(var(--primary))' },
  { name: 'For Sale', value: 288, color: 'hsl(var(--success))' },
];

const salesHistory = [
  { month: 'Jan', sales: 42 },
  { month: 'Feb', sales: 38 },
  { month: 'Mar', sales: 51 },
  { month: 'Apr', sales: 63 },
  { month: 'May', sales: 58 },
  { month: 'Jun', sales: 72 },
];

const Dashboard = () => {
  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-3xl font-bold text-foreground">Dashboard</h1>
        <p className="text-muted-foreground mt-1">Overview of your dealership network inventory</p>
      </div>

      {/* Stats Grid */}
      <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
        <StatCard
          title="Total Inventory"
          value="720"
          icon={Car}
          trend={{ value: '12.5%', isPositive: true }}
        />
        <StatCard
          title="Active Dealers"
          value="24"
          icon={Building2}
          trend={{ value: '3 new', isPositive: true }}
        />
        <StatCard
          title="Regions"
          value="8"
          icon={MapPin}
        />
        <StatCard
          title="Monthly Sales"
          value="72"
          icon={TrendingUp}
          trend={{ value: '8.2%', isPositive: true }}
        />
      </div>

      {/* Charts Grid */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-6 shadow-card">
          <h3 className="text-lg font-semibold text-foreground mb-4">Inventory by Model</h3>
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={inventoryByModel}>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
              <XAxis dataKey="name" stroke="hsl(var(--muted-foreground))" />
              <YAxis stroke="hsl(var(--muted-foreground))" />
              <Tooltip 
                contentStyle={{ 
                  backgroundColor: 'hsl(var(--card))',
                  border: '1px solid hsl(var(--border))',
                  borderRadius: '8px'
                }}
              />
              <Bar dataKey="count" fill="hsl(var(--primary))" radius={[8, 8, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </Card>

        <Card className="p-6 shadow-card">
          <h3 className="text-lg font-semibold text-foreground mb-4">Inventory by Dealer</h3>
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={inventoryByDealer} layout="vertical">
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
              <XAxis type="number" stroke="hsl(var(--muted-foreground))" />
              <YAxis dataKey="name" type="category" stroke="hsl(var(--muted-foreground))" width={120} />
              <Tooltip 
                contentStyle={{ 
                  backgroundColor: 'hsl(var(--card))',
                  border: '1px solid hsl(var(--border))',
                  borderRadius: '8px'
                }}
              />
              <Bar dataKey="count" fill="hsl(var(--accent))" radius={[0, 8, 8, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </Card>

        <Card className="p-6 shadow-card">
          <h3 className="text-lg font-semibold text-foreground mb-4">Vehicles by Status</h3>
          <ResponsiveContainer width="100%" height={300}>
            <PieChart>
              <Pie
                data={statusData}
                cx="50%"
                cy="50%"
                labelLine={false}
                label={({ name, percent }) => `${name}: ${(percent * 100).toFixed(0)}%`}
                outerRadius={100}
                fill="#8884d8"
                dataKey="value"
              >
                {statusData.map((entry, index) => (
                  <Cell key={`cell-${index}`} fill={entry.color} />
                ))}
              </Pie>
              <Tooltip 
                contentStyle={{ 
                  backgroundColor: 'hsl(var(--card))',
                  border: '1px solid hsl(var(--border))',
                  borderRadius: '8px'
                }}
              />
            </PieChart>
          </ResponsiveContainer>
        </Card>

        <Card className="p-6 shadow-card">
          <h3 className="text-lg font-semibold text-foreground mb-4">Sales History</h3>
          <ResponsiveContainer width="100%" height={300}>
            <LineChart data={salesHistory}>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
              <XAxis dataKey="month" stroke="hsl(var(--muted-foreground))" />
              <YAxis stroke="hsl(var(--muted-foreground))" />
              <Tooltip 
                contentStyle={{ 
                  backgroundColor: 'hsl(var(--card))',
                  border: '1px solid hsl(var(--border))',
                  borderRadius: '8px'
                }}
              />
              <Line 
                type="monotone" 
                dataKey="sales" 
                stroke="hsl(var(--success))" 
                strokeWidth={3}
                dot={{ fill: 'hsl(var(--success))', r: 6 }}
              />
            </LineChart>
          </ResponsiveContainer>
        </Card>
      </div>
    </div>
  );
};

export default Dashboard;

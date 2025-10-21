import { useState } from 'react';
import { Card } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { Badge } from '@/components/ui/badge';
import { Search, Filter, Download } from 'lucide-react';

const mockInventory = [
  { id: 1, vin: '1HGBH41JXMN109186', model: 'Model S', year: 2024, trim: 'Long Range', dealer: 'AutoMax West', region: 'West', price: 89990, status: 'For Sale' },
  { id: 2, vin: '2FMDK3GC8DBA33452', model: 'Model 3', year: 2024, trim: 'Performance', dealer: 'Premier Motors', region: 'East', price: 54990, status: 'In Transit' },
  { id: 3, vin: '5YJSA1E26HF123456', model: 'Model X', year: 2023, trim: 'Plaid', dealer: 'Elite Auto', region: 'South', price: 109990, status: 'For Sale' },
  { id: 4, vin: '5YJ3E1EA9JF012345', model: 'Model Y', year: 2024, trim: 'Standard Range', dealer: 'City Cars', region: 'Midwest', price: 47990, status: 'In Production' },
  { id: 5, vin: '7G2FQNEC2P0123456', model: 'Cybertruck', year: 2024, trim: 'Foundation', dealer: 'Valley Motors', region: 'West', price: 79990, status: 'For Sale' },
  { id: 6, vin: '1HGBH41JXMN109187', model: 'Model S', year: 2023, trim: 'Plaid', dealer: 'AutoMax West', region: 'West', price: 119990, status: 'For Sale' },
  { id: 7, vin: '5YJSA1E26HF123457', model: 'Model 3', year: 2024, trim: 'Long Range', dealer: 'Premier Motors', region: 'East', price: 47490, status: 'In Transit' },
  { id: 8, vin: '5YJ3E1EA9JF012346', model: 'Model Y', year: 2024, trim: 'Performance', dealer: 'Elite Auto', region: 'South', price: 52490, status: 'For Sale' },
];

const Inventory = () => {
  const [searchTerm, setSearchTerm] = useState('');
  const [modelFilter, setModelFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');

  const filteredInventory = mockInventory.filter(item => {
    const matchesSearch = 
      item.vin.toLowerCase().includes(searchTerm.toLowerCase()) ||
      item.model.toLowerCase().includes(searchTerm.toLowerCase()) ||
      item.dealer.toLowerCase().includes(searchTerm.toLowerCase());
    
    const matchesModel = modelFilter === 'all' || item.model === modelFilter;
    const matchesStatus = statusFilter === 'all' || item.status === statusFilter;

    return matchesSearch && matchesModel && matchesStatus;
  });

  const getStatusBadge = (status: string) => {
    switch (status) {
      case 'For Sale':
        return <Badge className="bg-success text-success-foreground">{status}</Badge>;
      case 'In Transit':
        return <Badge className="bg-primary text-primary-foreground">{status}</Badge>;
      case 'In Production':
        return <Badge className="bg-accent text-accent-foreground">{status}</Badge>;
      default:
        return <Badge>{status}</Badge>;
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-foreground">Inventory Browser</h1>
          <p className="text-muted-foreground mt-1">Search and filter available vehicles</p>
        </div>
        <Button className="gap-2 bg-gradient-primary shadow-elevated">
          <Download className="h-4 w-4" />
          Export
        </Button>
      </div>

      <Card className="p-6 shadow-card">
        <div className="flex flex-col gap-4 md:flex-row md:items-end">
          <div className="flex-1">
            <label className="text-sm font-medium text-foreground mb-2 block">Search</label>
            <div className="relative">
              <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                placeholder="Search by VIN, model, or dealer..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="pl-9"
              />
            </div>
          </div>
          
          <div className="w-full md:w-48">
            <label className="text-sm font-medium text-foreground mb-2 block">Model</label>
            <Select value={modelFilter} onValueChange={setModelFilter}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Models</SelectItem>
                <SelectItem value="Model S">Model S</SelectItem>
                <SelectItem value="Model 3">Model 3</SelectItem>
                <SelectItem value="Model X">Model X</SelectItem>
                <SelectItem value="Model Y">Model Y</SelectItem>
                <SelectItem value="Cybertruck">Cybertruck</SelectItem>
              </SelectContent>
            </Select>
          </div>

          <div className="w-full md:w-48">
            <label className="text-sm font-medium text-foreground mb-2 block">Status</label>
            <Select value={statusFilter} onValueChange={setStatusFilter}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All Statuses</SelectItem>
                <SelectItem value="For Sale">For Sale</SelectItem>
                <SelectItem value="In Transit">In Transit</SelectItem>
                <SelectItem value="In Production">In Production</SelectItem>
              </SelectContent>
            </Select>
          </div>

          <Button variant="outline" className="gap-2">
            <Filter className="h-4 w-4" />
            More Filters
          </Button>
        </div>
      </Card>

      <Card className="shadow-card">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>VIN</TableHead>
              <TableHead>Model</TableHead>
              <TableHead>Year</TableHead>
              <TableHead>Trim</TableHead>
              <TableHead>Dealer</TableHead>
              <TableHead>Region</TableHead>
              <TableHead>Price</TableHead>
              <TableHead>Status</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {filteredInventory.map((item) => (
              <TableRow key={item.id} className="hover:bg-muted/50">
                <TableCell className="font-mono text-xs">{item.vin}</TableCell>
                <TableCell className="font-medium">{item.model}</TableCell>
                <TableCell>{item.year}</TableCell>
                <TableCell>{item.trim}</TableCell>
                <TableCell>{item.dealer}</TableCell>
                <TableCell>{item.region}</TableCell>
                <TableCell className="font-semibold">${item.price.toLocaleString()}</TableCell>
                <TableCell>{getStatusBadge(item.status)}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Card>

      <div className="text-sm text-muted-foreground">
        Showing {filteredInventory.length} of {mockInventory.length} vehicles
      </div>
    </div>
  );
};

export default Inventory;

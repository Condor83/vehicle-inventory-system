import { useState, useEffect } from 'react';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Checkbox } from '@/components/ui/checkbox';
import { RefreshCw, CheckCircle, Loader2, Coins, TrendingUp } from 'lucide-react';
import { useToast } from '@/hooks/use-toast';
import { Progress } from '@/components/ui/progress';

const models = [
  { id: 'model-s', name: 'Model S', dealers: 12 },
  { id: 'model-3', name: 'Model 3', dealers: 18 },
  { id: 'model-x', name: 'Model X', dealers: 10 },
  { id: 'model-y', name: 'Model Y', dealers: 16 },
  { id: 'cybertruck', name: 'Cybertruck', dealers: 8 },
];

const STORAGE_KEY = 'autoscout_token_usage';
const TOKENS_PER_MODEL = 2500; // Average tokens per model sync
const MONTHLY_LIMIT = 50000;

interface TokenUsage {
  totalTokens: number;
  lastSyncTokens: number;
  monthlyUsed: number;
  lastResetDate: string;
}

const Sync = () => {
  const [selectedModels, setSelectedModels] = useState<string[]>([]);
  const [isSyncing, setIsSyncing] = useState(false);
  const [syncComplete, setSyncComplete] = useState(false);
  const [tokenUsage, setTokenUsage] = useState<TokenUsage>(() => {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored) {
      const data = JSON.parse(stored);
      // Check if we need to reset monthly counter
      const lastReset = new Date(data.lastResetDate);
      const now = new Date();
      if (now.getMonth() !== lastReset.getMonth() || now.getFullYear() !== lastReset.getFullYear()) {
        return {
          totalTokens: data.totalTokens,
          lastSyncTokens: data.lastSyncTokens,
          monthlyUsed: 0,
          lastResetDate: now.toISOString(),
        };
      }
      return data;
    }
    return {
      totalTokens: 0,
      lastSyncTokens: 0,
      monthlyUsed: 0,
      lastResetDate: new Date().toISOString(),
    };
  });
  const { toast } = useToast();

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(tokenUsage));
  }, [tokenUsage]);

  const handleToggleModel = (modelId: string) => {
    setSelectedModels(prev =>
      prev.includes(modelId)
        ? prev.filter(id => id !== modelId)
        : [...prev, modelId]
    );
  };

  const handleSelectAll = () => {
    if (selectedModels.length === models.length) {
      setSelectedModels([]);
    } else {
      setSelectedModels(models.map(m => m.id));
    }
  };

  const handleSync = () => {
    if (selectedModels.length === 0) {
      toast({
        title: 'No models selected',
        description: 'Please select at least one model to sync',
        variant: 'destructive',
      });
      return;
    }

    setIsSyncing(true);
    setSyncComplete(false);

    // Simulate sync process
    setTimeout(() => {
      // Calculate tokens used for this sync
      const tokensUsed = selectedModels.length * TOKENS_PER_MODEL;
      
      // Update token usage
      setTokenUsage(prev => ({
        totalTokens: prev.totalTokens + tokensUsed,
        lastSyncTokens: tokensUsed,
        monthlyUsed: prev.monthlyUsed + tokensUsed,
        lastResetDate: prev.lastResetDate,
      }));

      setIsSyncing(false);
      setSyncComplete(true);
      toast({
        title: 'Sync complete',
        description: `Successfully synced ${selectedModels.length} model(s) using ${tokensUsed.toLocaleString()} tokens`,
      });

      // Reset after 3 seconds
      setTimeout(() => {
        setSyncComplete(false);
      }, 3000);
    }, 3000);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-foreground">Sync Inventory</h1>
        <p className="text-muted-foreground mt-1">Run scraping service across dealer network</p>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2 p-6 shadow-card">
          <div className="flex items-center justify-between mb-6">
            <h3 className="text-lg font-semibold text-foreground">Select Models to Sync</h3>
            <Button variant="outline" size="sm" onClick={handleSelectAll}>
              {selectedModels.length === models.length ? 'Deselect All' : 'Select All'}
            </Button>
          </div>

          <div className="space-y-3 mb-8">
            {models.map((model) => (
              <div
                key={model.id}
                className={`
                  flex items-center justify-between p-4 rounded-lg border-2 transition-all cursor-pointer
                  ${selectedModels.includes(model.id) 
                    ? 'border-primary bg-primary/5' 
                    : 'border-border hover:border-muted-foreground'
                  }
                `}
                onClick={() => handleToggleModel(model.id)}
              >
                <div className="flex items-center gap-3">
                  <Checkbox
                    checked={selectedModels.includes(model.id)}
                    onCheckedChange={() => handleToggleModel(model.id)}
                  />
                  <div>
                    <p className="font-medium text-foreground">{model.name}</p>
                    <p className="text-sm text-muted-foreground">{model.dealers} dealers</p>
                  </div>
                </div>
                {selectedModels.includes(model.id) && (
                  <CheckCircle className="h-5 w-5 text-primary" />
                )}
              </div>
            ))}
          </div>

          <Button
            onClick={handleSync}
            disabled={isSyncing || selectedModels.length === 0}
            className="w-full gap-2 bg-gradient-primary shadow-elevated py-6 text-base"
          >
            {isSyncing ? (
              <>
                <Loader2 className="h-5 w-5 animate-spin" />
                Syncing {selectedModels.length} Model(s)...
              </>
            ) : syncComplete ? (
              <>
                <CheckCircle className="h-5 w-5" />
                Sync Complete!
              </>
            ) : (
              <>
                <RefreshCw className="h-5 w-5" />
                Start Sync
              </>
            )}
          </Button>
        </Card>

        <div className="space-y-6">
          <Card className="p-6 shadow-card bg-gradient-card border-accent/20">
            <div className="flex items-center gap-3 mb-4">
              <div className="rounded-lg bg-gradient-accent p-2">
                <Coins className="h-5 w-5 text-accent-foreground" />
              </div>
              <div>
                <h3 className="font-semibold text-foreground">Token Usage</h3>
                <p className="text-xs text-muted-foreground">Firecrawl API Credits</p>
              </div>
            </div>
            
            <div className="space-y-4">
              <div>
                <div className="flex items-baseline gap-2 mb-1">
                  <span className="text-3xl font-bold text-foreground">
                    {tokenUsage.monthlyUsed.toLocaleString()}
                  </span>
                  <span className="text-sm text-muted-foreground">
                    / {MONTHLY_LIMIT.toLocaleString()}
                  </span>
                </div>
                <p className="text-xs text-muted-foreground mb-2">Tokens used this month</p>
                <Progress 
                  value={(tokenUsage.monthlyUsed / MONTHLY_LIMIT) * 100} 
                  className="h-2"
                />
              </div>

              <div className="pt-4 border-t border-border space-y-2">
                <div className="flex justify-between text-sm">
                  <span className="text-muted-foreground">Last Sync:</span>
                  <span className="font-semibold text-foreground">
                    {tokenUsage.lastSyncTokens.toLocaleString()} tokens
                  </span>
                </div>
                <div className="flex justify-between text-sm">
                  <span className="text-muted-foreground">Total Used:</span>
                  <span className="font-semibold text-foreground">
                    {tokenUsage.totalTokens.toLocaleString()} tokens
                  </span>
                </div>
                <div className="flex justify-between text-sm">
                  <span className="text-muted-foreground">Remaining:</span>
                  <span className={`font-semibold ${
                    (MONTHLY_LIMIT - tokenUsage.monthlyUsed) < 5000 
                      ? 'text-destructive' 
                      : 'text-success'
                  }`}>
                    {(MONTHLY_LIMIT - tokenUsage.monthlyUsed).toLocaleString()} tokens
                  </span>
                </div>
              </div>
            </div>
          </Card>

          <Card className="p-6 shadow-card">
            <h3 className="font-semibold text-foreground mb-4">Sync Process</h3>
            <ol className="space-y-3 text-sm text-muted-foreground">
              <li className="flex gap-2">
                <span className="font-semibold text-primary">1.</span>
                <span>Select models to scrape</span>
              </li>
              <li className="flex gap-2">
                <span className="font-semibold text-primary">2.</span>
                <span>Service crawls dealer websites</span>
              </li>
              <li className="flex gap-2">
                <span className="font-semibold text-primary">3.</span>
                <span>Extracts inventory data</span>
              </li>
              <li className="flex gap-2">
                <span className="font-semibold text-primary">4.</span>
                <span>Updates database with new listings</span>
              </li>
            </ol>
          </Card>

          <Card className="p-6 shadow-card">
            <h3 className="font-semibold text-foreground mb-4">Last Sync</h3>
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-muted-foreground">Date:</span>
                <span className="font-medium text-foreground">June 15, 2024</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-foreground">Models:</span>
                <span className="font-medium text-foreground">5</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-foreground">Records Found:</span>
                <span className="font-medium text-foreground">147</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-foreground">Duration:</span>
                <span className="font-medium text-foreground">2m 34s</span>
              </div>
            </div>
          </Card>

          <Card className="p-6 shadow-card border-accent">
            <div className="flex items-start gap-3">
              <RefreshCw className="h-5 w-5 text-accent mt-0.5" />
              <div>
                <h4 className="font-semibold text-foreground mb-1">Auto-Sync</h4>
                <p className="text-sm text-muted-foreground">
                  Enable automatic daily syncs in settings
                </p>
              </div>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
};

export default Sync;

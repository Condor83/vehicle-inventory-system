import { useState } from 'react';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Upload as UploadIcon, FileSpreadsheet, CheckCircle, AlertCircle } from 'lucide-react';
import { useToast } from '@/hooks/use-toast';

const Upload = () => {
  const [isDragging, setIsDragging] = useState(false);
  const [uploadStatus, setUploadStatus] = useState<'idle' | 'uploading' | 'success' | 'error'>('idle');
  const { toast } = useToast();

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = () => {
    setIsDragging(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    handleFileUpload(e.dataTransfer.files);
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) {
      handleFileUpload(e.target.files);
    }
  };

  const handleFileUpload = (files: FileList) => {
    const file = files[0];
    if (!file) return;

    // Validate file type
    const validTypes = ['application/vnd.ms-excel', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'text/csv'];
    if (!validTypes.includes(file.type)) {
      toast({
        title: 'Invalid file type',
        description: 'Please upload a valid spreadsheet file (.xlsx, .xls, or .csv)',
        variant: 'destructive',
      });
      return;
    }

    // Simulate upload process
    setUploadStatus('uploading');
    
    setTimeout(() => {
      setUploadStatus('success');
      toast({
        title: 'Upload successful',
        description: `${file.name} has been processed and inventory data has been updated.`,
      });

      // Reset after 3 seconds
      setTimeout(() => {
        setUploadStatus('idle');
      }, 3000);
    }, 2000);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-foreground">Upload Inventory</h1>
        <p className="text-muted-foreground mt-1">Upload spreadsheet to update VIN database</p>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2 p-8 shadow-card">
          <div
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
            className={`
              border-2 border-dashed rounded-xl p-12 text-center transition-all duration-300
              ${isDragging ? 'border-primary bg-primary/5 scale-[1.02]' : 'border-border'}
              ${uploadStatus === 'success' ? 'border-success bg-success/5' : ''}
              ${uploadStatus === 'error' ? 'border-destructive bg-destructive/5' : ''}
            `}
          >
            {uploadStatus === 'idle' && (
              <>
                <div className="flex justify-center mb-6">
                  <div className="rounded-full bg-gradient-primary p-6">
                    <UploadIcon className="h-12 w-12 text-primary-foreground" />
                  </div>
                </div>
                <h3 className="text-xl font-semibold text-foreground mb-2">
                  Drop your spreadsheet here
                </h3>
                <p className="text-muted-foreground mb-6">
                  or click to browse files
                </p>
                <input
                  type="file"
                  id="file-upload"
                  className="hidden"
                  accept=".xlsx,.xls,.csv"
                  onChange={handleFileSelect}
                />
                <Button 
                  asChild
                  className="bg-gradient-primary shadow-elevated"
                >
                  <label htmlFor="file-upload" className="cursor-pointer">
                    Select File
                  </label>
                </Button>
              </>
            )}

            {uploadStatus === 'uploading' && (
              <>
                <div className="flex justify-center mb-6">
                  <div className="rounded-full bg-gradient-accent p-6 animate-pulse">
                    <FileSpreadsheet className="h-12 w-12 text-accent-foreground" />
                  </div>
                </div>
                <h3 className="text-xl font-semibold text-foreground mb-2">
                  Processing inventory data...
                </h3>
                <p className="text-muted-foreground">
                  Uploading and validating VIN records
                </p>
              </>
            )}

            {uploadStatus === 'success' && (
              <>
                <div className="flex justify-center mb-6">
                  <div className="rounded-full bg-success p-6">
                    <CheckCircle className="h-12 w-12 text-success-foreground" />
                  </div>
                </div>
                <h3 className="text-xl font-semibold text-foreground mb-2">
                  Upload complete!
                </h3>
                <p className="text-muted-foreground">
                  Inventory database has been updated
                </p>
              </>
            )}

            {uploadStatus === 'error' && (
              <>
                <div className="flex justify-center mb-6">
                  <div className="rounded-full bg-destructive p-6">
                    <AlertCircle className="h-12 w-12 text-destructive-foreground" />
                  </div>
                </div>
                <h3 className="text-xl font-semibold text-foreground mb-2">
                  Upload failed
                </h3>
                <p className="text-muted-foreground mb-6">
                  There was an error processing your file
                </p>
                <Button onClick={() => setUploadStatus('idle')}>
                  Try Again
                </Button>
              </>
            )}
          </div>
        </Card>

        <div className="space-y-6">
          <Card className="p-6 shadow-card">
            <h3 className="font-semibold text-foreground mb-4">File Requirements</h3>
            <ul className="space-y-2 text-sm text-muted-foreground">
              <li className="flex items-start gap-2">
                <span className="text-success mt-0.5">•</span>
                <span>Supported formats: .xlsx, .xls, .csv</span>
              </li>
              <li className="flex items-start gap-2">
                <span className="text-success mt-0.5">•</span>
                <span>Maximum file size: 10MB</span>
              </li>
              <li className="flex items-start gap-2">
                <span className="text-success mt-0.5">•</span>
                <span>Required columns: VIN, Model, Year, Dealer</span>
              </li>
              <li className="flex items-start gap-2">
                <span className="text-success mt-0.5">•</span>
                <span>VIN format: 17 characters</span>
              </li>
            </ul>
          </Card>

          <Card className="p-6 shadow-card">
            <h3 className="font-semibold text-foreground mb-4">How It Works</h3>
            <ol className="space-y-3 text-sm text-muted-foreground">
              <li className="flex gap-2">
                <span className="font-semibold text-primary">1.</span>
                <span>Upload your inventory spreadsheet</span>
              </li>
              <li className="flex gap-2">
                <span className="font-semibold text-primary">2.</span>
                <span>System validates VIN data</span>
              </li>
              <li className="flex gap-2">
                <span className="font-semibold text-primary">3.</span>
                <span>Records are upserted into database</span>
              </li>
              <li className="flex gap-2">
                <span className="font-semibold text-primary">4.</span>
                <span>Dashboard updates with new data</span>
              </li>
            </ol>
          </Card>
        </div>
      </div>
    </div>
  );
};

export default Upload;

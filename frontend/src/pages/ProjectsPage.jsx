import React, { useEffect, useState, useCallback } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  FolderGit2,
  FolderPlus,
  FileCode,
  Bug,
  ArrowRight,
  RefreshCw,
  FolderTree,
  ScanSearch,
  X,
  CheckCircle2,
  AlertCircle,
  Trash2,
} from 'lucide-react';
import { ErrorBanner } from '../components/ErrorBanner';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { Card, CardHeader, CardContent } from '../components/ui/Card';
import { Modal } from '../components/ui/Modal';
import { Skeleton } from '../components/ui/Skeleton';
import {
  getProjects,
  registerProject,
  deleteProject,
  getProjectTree,
  getProjectFile,
  scanProjectErrors,
  getApiErrorMessage,
} from '../api/client';

export const ProjectsPage = () => {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const paramProjectId = searchParams.get('projectId') || '';

  const [projects, setProjects] = useState([]);
  const [selectedProjectId, setSelectedProjectId] = useState(paramProjectId);
  const [fileTree, setFileTree] = useState([]);
  const [loading, setLoading] = useState(true);
  const [treeLoading, setTreeLoading] = useState(false);
  const [error, setError] = useState('');

  // Register Project Modal state
  const [isRegisterOpen, setIsRegisterOpen] = useState(false);
  const [newProjPath, setNewProjPath] = useState('');
  const [newProjName, setNewProjName] = useState('');
  const [newProjDesc, setNewProjDesc] = useState('');
  const [registering, setRegistering] = useState(false);
  const [registerError, setRegisterError] = useState('');

  // Scan for Errors state
  const [scanning, setScanning] = useState(false);
  const [scanResult, setScanResult] = useState(null);

  // File Inspector state
  const [selectedFile, setSelectedFile] = useState('');
  const [fileContent, setFileContent] = useState('');
  const [fileLoading, setFileLoading] = useState(false);

  // Remove Project Modal state
  const [isDeleteModalOpen, setIsDeleteModalOpen] = useState(false);
  const [deletingProject, setDeletingProject] = useState(false);

  const fetchProjectsList = useCallback(async () => {
    try {
      setLoading(true);
      setError('');
      const data = await getProjects();
      const list = data || [];
      setProjects(list);
      if (list.length > 0) {
        const initial =
          paramProjectId && list.some((p) => p.id === paramProjectId)
            ? paramProjectId
            : list[0].id;
        setSelectedProjectId(initial);
      }
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to load projects.'));
    } finally {
      setLoading(false);
    }
  }, [paramProjectId]);

  useEffect(() => {
    let active = true;
    getProjects()
      .then((data) => {
        if (!active) return;
        const list = data || [];
        setProjects(list);
        setError('');
        if (list.length > 0) {
          const initial =
            paramProjectId && list.some((p) => p.id === paramProjectId)
              ? paramProjectId
              : list[0].id;
          setSelectedProjectId(initial);
        }
      })
      .catch((err) => {
        if (!active) return;
        setError(getApiErrorMessage(err, 'Failed to load projects.'));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [paramProjectId]);

  useEffect(() => {
    if (!selectedProjectId) return;
    let active = true;
    const loadTree = async () => {
      try {
        setTreeLoading(true);
        const tree = await getProjectTree(selectedProjectId);
        if (active) {
          setFileTree(tree.files || []);
        }
      } catch (err) {
        if (active) {
          setError(getApiErrorMessage(err, 'Failed to load project file tree.'));
          setFileTree([]);
        }
      } finally {
        if (active) setTreeLoading(false);
      }
    };
    loadTree();
    return () => {
      active = false;
    };
  }, [selectedProjectId]);

  const handleSelectProject = (id) => {
    setSelectedProjectId(id);
    setSearchParams({ projectId: id });
    setScanResult(null);
    setSelectedFile('');
    setFileContent('');
  };

  const handleRegisterSubmit = async (e) => {
    e.preventDefault();
    if (!newProjPath.trim()) {
      setRegisterError('Please enter a local Python project directory path.');
      return;
    }
    try {
      setRegistering(true);
      setRegisterError('');
      const created = await registerProject({
        path: newProjPath.trim(),
        name: newProjName.trim() || undefined,
        description: newProjDesc.trim() || undefined,
      });
      setIsRegisterOpen(false);
      setNewProjPath('');
      setNewProjName('');
      setNewProjDesc('');
      const updated = await getProjects();
      setProjects(updated || []);
      handleSelectProject(created.id);
    } catch (err) {
      setRegisterError(getApiErrorMessage(err, 'Failed to register project directory.'));
    } finally {
      setRegistering(false);
    }
  };

  const handleScanErrors = async () => {
    if (!activeProject) return;
    try {
      setScanning(true);
      setError('');
      const res = await scanProjectErrors(activeProject.id);
      setScanResult(res);
      const updated = await getProjects();
      setProjects(updated || []);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to scan project for errors.'));
    } finally {
      setScanning(false);
    }
  };

  const handleInspectFile = async (filePath) => {
    if (!activeProject) return;
    if (selectedFile === filePath) {
      setSelectedFile('');
      setFileContent('');
      return;
    }
    try {
      setSelectedFile(filePath);
      setFileLoading(true);
      const res = await getProjectFile(activeProject.id, filePath);
      setFileContent(res.content || '');
    } catch (err) {
      setFileContent(`// Error reading file: ${getApiErrorMessage(err)}`);
    } finally {
      setFileLoading(false);
    }
  };

  const handleConfirmDeleteProject = async () => {
    if (!activeProject) return;
    try {
      setDeletingProject(true);
      setError('');
      await deleteProject(activeProject.id);
      setIsDeleteModalOpen(false);
      setScanResult(null);
      setSelectedFile('');
      setFileContent('');
      const updated = await getProjects();
      const list = updated || [];
      setProjects(list);
      if (list.length > 0) {
        setSelectedProjectId(list[0].id);
        setSearchParams({ projectId: list[0].id });
      } else {
        setSelectedProjectId('');
        setFileTree([]);
        setSearchParams({});
      }
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to remove project.'));
    } finally {
      setDeletingProject(false);
    }
  };

  const activeProject =
    projects.find((p) => p.id === selectedProjectId) || projects[0];

  return (
    <div className="space-y-6">
      {/* Header Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-base sm:text-lg font-semibold text-[var(--text-primary)] tracking-tight">
            Repository Manager
          </h1>
          <p className="text-xs text-[var(--text-secondary)] mt-0.5">
            Target Python codebases inspected for defects, AST patch validation, and verification test suites
          </p>
        </div>

        <div className="flex items-center gap-2.5 shrink-0">
          <Button
            variant="secondary"
            size="sm"
            icon={RefreshCw}
            onClick={fetchProjectsList}
            disabled={loading}
          >
            Rescan Projects
          </Button>
          <Button
            variant="primary"
            size="sm"
            icon={FolderPlus}
            onClick={() => {
              setRegisterError('');
              setIsRegisterOpen(true);
            }}
          >
            Register Project
          </Button>
        </div>
      </div>

      <ErrorBanner message={error} onRetry={fetchProjectsList} />

      {loading ? (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-4 space-y-3">
            <Skeleton className="h-20 w-full" />
            <Skeleton className="h-20 w-full" />
            <Skeleton className="h-20 w-full" />
          </div>
          <div className="lg:col-span-8">
            <Skeleton className="h-96 w-full" />
          </div>
        </div>
      ) : !activeProject ? (
        <div className="surface-card p-12 text-center text-xs text-[var(--text-secondary)]">
          No monitored projects found in database.
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Left Column: Project Selector List */}
          <div className="lg:col-span-4 space-y-3">
            <div className="text-[11px] font-sans font-medium uppercase tracking-wider text-[var(--text-secondary)] px-1">
              Registered Targets ({projects.length})
            </div>
            <div className="space-y-2">
              {projects.map((proj) => {
                const isSelected = proj.id === activeProject.id;
                return (
                  <div
                    key={proj.id}
                    onClick={() => handleSelectProject(proj.id)}
                    className={`p-3.5 rounded-md border transition-colors cursor-pointer ${
                      isSelected
                        ? 'bg-[var(--surface-secondary)] border-[var(--accent-primary)]'
                        : 'bg-[var(--surface-primary)] border-[var(--border-subtle)] hover:border-[var(--border-strong)]'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-xs text-[var(--text-primary)] truncate font-sans">
                        {proj.name}
                      </span>
                      <Badge
                        variant={isSelected ? 'accent' : 'neutral'}
                        size="xs"
                      >
                        {proj.framework || proj.language}
                      </Badge>
                    </div>
                    <p className="text-[11px] text-[var(--text-secondary)] line-clamp-2 mt-1 leading-relaxed font-sans">
                      {proj.description}
                    </p>
                    <div className="mt-2.5 pt-2 border-t border-[var(--border-subtle)] flex items-center justify-between text-[11px] text-[var(--text-secondary)]">
                      <span className="font-mono">{proj.id}</span>
                      <span className="text-[var(--success-strong)] font-sans font-medium">
                        {proj.status || 'Active'}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Right Column: Detailed Repository Inspector */}
          <div className="lg:col-span-8 space-y-5">
            <Card variant="primary">
              <CardHeader
                title={activeProject.name}
                subtitle={activeProject.id}
                icon={FolderGit2}
                badge={
                  <Badge variant="verified" size="xs">
                    {activeProject.status || 'Active'}
                  </Badge>
                }
                actions={
                  <div className="flex flex-wrap items-center gap-2">
                    <Button
                      variant="destructive"
                      size="sm"
                      icon={Trash2}
                      onClick={() => setIsDeleteModalOpen(true)}
                    >
                      Remove
                    </Button>
                    <Button
                      variant="secondary"
                      size="sm"
                      icon={ScanSearch}
                      loading={scanning}
                      onClick={handleScanErrors}
                    >
                      {scanning ? 'Scanning Tests...' : 'Scan for Errors'}
                    </Button>
                    <Button
                      variant="primary"
                      size="sm"
                      icon={Bug}
                      iconRight={ArrowRight}
                      onClick={() =>
                        navigate(
                          `/issues?projectId=${encodeURIComponent(activeProject.id)}`
                        )
                      }
                    >
                      Inspect Registered Bugs
                    </Button>
                  </div>
                }
              />

              <CardContent className="space-y-5">
                <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
                  {activeProject.description}
                </p>

                {/* Technical Metadata Grid */}
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                  <div className="surface-card-subtle p-3">
                    <span className="text-[10px] font-sans font-medium uppercase tracking-wider text-[var(--text-secondary)] block">
                      Language
                    </span>
                    <span className="text-xs font-semibold text-[var(--text-primary)] mt-1 block font-sans">
                      {activeProject.language}
                    </span>
                  </div>
                  <div className="surface-card-subtle p-3">
                    <span className="text-[10px] font-sans font-medium uppercase tracking-wider text-[var(--text-secondary)] block">
                      Framework
                    </span>
                    <span className="text-xs font-semibold text-[var(--text-primary)] mt-1 block font-sans">
                      {activeProject.framework}
                    </span>
                  </div>
                  <div className="surface-card-subtle p-3">
                    <span className="text-[10px] font-sans font-medium uppercase tracking-wider text-[var(--text-secondary)] block">
                      Test Runner
                    </span>
                    <span className="text-xs font-semibold text-[var(--text-primary)] mt-1 block font-sans">
                      {activeProject.test_framework || 'Unknown'}
                    </span>
                  </div>
                  <div className="surface-card-subtle p-3">
                    <span className="text-[10px] font-sans font-medium uppercase tracking-wider text-[var(--text-secondary)] block">
                      Source Files
                    </span>
                    <span className="text-xs font-semibold text-[var(--success-strong)] mt-1 block font-sans tabular-nums">
                      {treeLoading ? '...' : `${fileTree.length} Files`}
                    </span>
                  </div>
                </div>

                {/* Scan for Errors Result Banner */}
                {scanResult && (
                  <div
                    className={`p-3.5 rounded-lg border text-xs space-y-2 ${
                      scanResult.status === 'passed'
                        ? 'status-verified border'
                        : scanResult.status === 'no_tests'
                        ? 'bg-amber-500/10 border-amber-500/25 text-[var(--warning-text)]'
                        : 'status-warning border'
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2 font-medium font-sans">
                        {scanResult.status === 'passed' ? (
                          <CheckCircle2 className="w-4 h-4 text-[var(--success-strong)] shrink-0" />
                        ) : (
                          <AlertCircle className="w-4 h-4 text-[var(--warning-strong)] shrink-0" />
                        )}
                        <span>{scanResult.message}</span>
                      </div>
                      {(scanResult.issues_created > 0 || scanResult.issues_skipped_duplicates > 0) && (
                        <Button
                          variant="primary"
                          size="xs"
                          iconRight={ArrowRight}
                          onClick={() =>
                            navigate(`/issues?projectId=${encodeURIComponent(activeProject.id)}`)
                          }
                        >
                          View Issues
                        </Button>
                      )}
                    </div>
                    {scanResult.total_tests > 0 && (
                      <div className="flex flex-wrap gap-3 text-[11px] font-mono tabular-nums text-[var(--text-secondary)]">
                        <span>Runner: {scanResult.test_framework}</span>
                        <span>Total: {scanResult.total_tests}</span>
                        <span className="text-[var(--success-strong)]">Passed: {scanResult.passed_tests}</span>
                        <span className="text-[var(--error-strong)]">Failed: {scanResult.failed_tests}</span>
                        <span>New Issues: {scanResult.issues_created}</span>
                      </div>
                    )}
                  </div>
                )}

                {/* Directory Explorer */}
                <div className="space-y-2.5">
                  <div className="flex items-center justify-between text-xs">
                    <div className="flex items-center gap-2 text-[var(--text-primary)] font-medium font-sans">
                      <FolderTree className="w-4 h-4 text-[var(--text-secondary)]" />
                      <span>Repository File Layout</span>
                      <span className="text-[11px] text-[var(--text-muted)] font-normal">(Click a file to inspect)</span>
                    </div>
                    <span className="text-[11px] font-mono text-[var(--text-muted)] truncate max-w-xs sm:max-w-md">
                      Path: {activeProject.path}
                    </span>
                  </div>

                  {treeLoading ? (
                    <div className="p-6 text-center text-xs text-[var(--text-secondary)] font-sans">
                      Scanning directory tree...
                    </div>
                  ) : fileTree.length === 0 ? (
                    <div className="p-6 text-center text-xs text-[var(--text-secondary)] font-sans">
                      No files located in target directory.
                    </div>
                  ) : (
                    <div className="code-editor-panel p-3 max-h-72 overflow-y-auto divide-y divide-[var(--border-subtle)]">
                      {fileTree.map((f, idx) => {
                        const isTest = f.includes('test_') || f.includes('_test.py') || f.includes('/tests/');
                        const isSelectedFile = selectedFile === f;
                        return (
                          <button
                            key={idx}
                            type="button"
                            onClick={() => handleInspectFile(f)}
                            className={`w-full text-left py-1.5 px-2 flex items-center justify-between text-xs rounded transition-colors cursor-pointer group ${
                              isSelectedFile ? 'bg-emerald-500/10 text-[var(--text-primary)]' : 'hover:bg-[var(--surface-secondary)]'
                            }`}
                          >
                            <div className="flex items-center gap-2 min-w-0">
                              <FileCode
                                className={`w-3.5 h-3.5 shrink-0 ${
                                  isTest ? 'text-[var(--warning-strong)]' : 'text-[var(--accent-text)]'
                                }`}
                              />
                              <span className="font-mono text-[11px] text-[var(--text-primary)] truncate">
                                {f}
                              </span>
                            </div>
                            <span className="text-[10px] font-sans text-[var(--text-secondary)]">
                              {isSelectedFile ? 'Hide' : isTest ? 'Test Suite' : 'Source Code'}
                            </span>
                          </button>
                        );
                      })}
                    </div>
                  )}

                  {/* Inline File Inspector */}
                  {selectedFile && (
                    <div className="code-editor-panel overflow-hidden mt-3">
                      <div className="bg-[var(--surface-code-header)] px-3.5 py-2 border-b border-[var(--border-subtle)] flex items-center justify-between text-[11px]">
                        <span className="font-mono text-[var(--text-primary)] truncate">{selectedFile}</span>
                        <button
                          type="button"
                          onClick={() => {
                            setSelectedFile('');
                            setFileContent('');
                          }}
                          className="text-[var(--text-secondary)] hover:text-white cursor-pointer"
                        >
                          <X className="w-3.5 h-3.5" />
                        </button>
                      </div>
                      <pre className="p-3 font-mono text-xs text-[var(--text-primary)] overflow-x-auto max-h-64 overflow-y-auto leading-relaxed">
                        {fileLoading ? 'Loading file contents...' : fileContent}
                      </pre>
                    </div>
                  )}
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      {/* Register Local Python Project Modal */}
      {isRegisterOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-xs"
          onClick={() => !registering && setIsRegisterOpen(false)}
        >
          <div
            className="relative w-full max-w-lg bg-[var(--surface-primary)] border border-[var(--border-strong)] rounded-lg shadow-2xl p-5 space-y-4"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3 className="text-sm font-semibold text-[var(--text-primary)] font-sans">
                  Register Local Python Project
                </h3>
                <p className="text-xs text-[var(--text-secondary)] mt-1 font-sans">
                  Enter the directory path of any local Python project to inspect files, detect tests, and debug failures autonomously.
                </p>
              </div>
              <button
                type="button"
                onClick={() => !registering && setIsRegisterOpen(false)}
                className="text-[var(--text-secondary)] hover:text-white p-1 rounded hover:bg-[#252932] transition-colors"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleRegisterSubmit} className="space-y-3.5">
              {registerError && (
                <div className="p-2.5 rounded bg-rose-500/10 border border-rose-500/30 text-xs text-[var(--error-text)] font-sans">
                  {registerError}
                </div>
              )}

              <div className="space-y-1">
                <label className="text-[11px] font-sans font-medium text-[var(--text-primary)] block">
                  Local Project Directory Path <span className="text-[var(--error-strong)]">*</span>
                </label>
                <input
                  type="text"
                  value={newProjPath}
                  onChange={(e) => setNewProjPath(e.target.value)}
                  placeholder="e.g. D:\projects\my-python-service"
                  className="w-full bg-[var(--surface-input)] border border-[var(--border-subtle)] rounded-md px-3 py-2 text-xs font-mono text-[var(--text-primary)] placeholder-[var(--text-muted)] focus:outline-none focus:border-[var(--accent-primary)]"
                  required
                />
              </div>

              <div className="space-y-1">
                <label className="text-xs font-sans font-medium text-[var(--text-primary)] block">
                  Project Name <span className="text-[var(--text-muted)]">(optional — auto-detected if blank)</span>
                </label>
                <input
                  type="text"
                  value={newProjName}
                  onChange={(e) => setNewProjName(e.target.value)}
                  placeholder="e.g. Billing Microservice"
                  className="w-full bg-[var(--surface-input)] border border-[var(--border-subtle)] rounded-md px-3 py-2 text-[13px] font-sans text-[var(--text-primary)] placeholder-[var(--text-muted)] focus:outline-none focus:border-[var(--accent-primary)]"
                />
              </div>

              <div className="space-y-1">
                <label className="text-xs font-sans font-medium text-[var(--text-primary)] block">
                  Description <span className="text-[var(--text-muted)]">(optional)</span>
                </label>
                <textarea
                  rows={2}
                  value={newProjDesc}
                  onChange={(e) => setNewProjDesc(e.target.value)}
                  placeholder="Brief summary of the Python repository..."
                  className="w-full bg-[var(--surface-input)] border border-[var(--border-subtle)] rounded-md px-3 py-2 text-[13px] font-sans text-[var(--text-primary)] placeholder-[var(--text-muted)] focus:outline-none focus:border-[var(--accent-primary)]"
                />
              </div>

              <div className="flex items-center justify-end gap-2.5 pt-2 border-t border-[var(--border-subtle)]">
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => setIsRegisterOpen(false)}
                  disabled={registering}
                >
                  Cancel
                </Button>
                <Button
                  type="submit"
                  variant="primary"
                  size="sm"
                  icon={FolderPlus}
                  loading={registering}
                >
                  {registering ? 'Inspecting & Registering...' : 'Register Project'}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}
      {/* Remove Project Confirmation Modal */}
      <Modal
        isOpen={isDeleteModalOpen}
        onClose={() => !deletingProject && setIsDeleteModalOpen(false)}
        title={`Remove "${activeProject?.name || 'Project'}"`}
        description="This removes the project and its associated issues and debugging history from DebugPilot. Your local source files on disk will NOT be deleted."
        confirmText="Remove Project"
        cancelText="Cancel"
        onConfirm={handleConfirmDeleteProject}
        loading={deletingProject}
        variant="destructive"
      />
    </div>
  );
};

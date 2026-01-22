"use client";

import { useState, useEffect } from 'react';

type FileModalProps = {
  isOpen: boolean;
  onClose: () => void;
  selectedFiles: Set<string>;
  setSelectedFiles: (files: Set<string>) => void;
};

export default function FileModal({ isOpen, onClose, selectedFiles, setSelectedFiles }: FileModalProps) {
  const [files, setFiles] = useState<string[]>([]);

  useEffect(() => {
    if (isOpen) {
      fetch('/api/files')
        .then((res) => res.json())
        .then((data) => setFiles(Array.isArray(data) ? data : (data.files ?? [])))
        .catch(() => setFiles([]));
    }
  }, [isOpen]);

  const handleFileChange = (file: string) => {
    const newSelection = new Set(selectedFiles);
    if (newSelection.has(file)) {
      newSelection.delete(file);
    } else {
      newSelection.add(file);
    }
    setSelectedFiles(newSelection);
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
      <div className="bg-white rounded-lg shadow-xl w-full max-w-md">
        {/* Modal Header */}
        <div className="p-4 border-b flex justify-between items-center">
          <h2 className="text-lg font-semibold">Select Documents</h2>
          <button onClick={onClose} className="text-gray-500 hover:text-gray-800">&times;</button>
        </div>

        {/* File List */}
        <div className="p-4 h-64 overflow-y-auto">
          {files.map(file => (
            <div key={file} className="flex items-center space-x-3 mb-2">
              <input
                type="checkbox"
                id={file}
                checked={selectedFiles.has(file)}
                onChange={() => handleFileChange(file)}
                className="h-4 w-4 rounded border-gray-300 text-black focus:ring-black"
              />
              <label htmlFor={file} className="text-sm text-gray-700">{file}</label>
            </div>
          ))}
        </div>

        {/* Modal Footer */}
        <div className="p-4 border-t flex justify-between items-center">
          <span className="text-sm text-gray-600">{selectedFiles.size} files selected</span>
          <label className="px-4 py-2 bg-black text-white text-sm font-medium rounded-md hover:bg-gray-800 cursor-pointer">
            Upload File
            <input
              type="file"
              className="hidden"
              onChange={async (e) => {
                const f = e.target.files?.[0];
                if (!f) return;

                const form = new FormData();
                form.append("file", f);

                try {
                  await fetch("/api/upload", { method: "POST", body: form });
                  // Refresh list
                  const res = await fetch("/api/files");
                  const data = await res.json();
                  setFiles(Array.isArray(data) ? data : (data.files ?? []));
                } catch {
                  // noop
                } finally {
                  // allow uploading same file again
                  e.target.value = "";
                }
              }}
            />
          </label>
        </div>
      </div>
    </div>
  );
}
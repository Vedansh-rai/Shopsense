'use client';

import { useCallback, useState } from 'react';
import { useDropzone } from 'react-dropzone';
import { motion, AnimatePresence } from 'framer-motion';
import { Upload, Image as ImageIcon, X, CheckCircle } from 'lucide-react';

/**
 * ImageDropzone — Drag-and-drop product image uploader.
 * 
 * Supports:
 *   - Drag & drop (visual feedback with animations)
 *   - Click to browse (fallback for mobile)
 *   - Image preview before submission
 *   - File type validation (JPEG, PNG, WebP)
 *   - Size limit enforcement (10MB)
 * 
 * WHY react-dropzone over native input[type=file]?
 *   - Drag & drop with visual feedback out of the box
 *   - Better UX: preview, validation, styling all handled
 *   - Accessible: keyboard navigation + screen reader support
 */
interface ImageDropzoneProps {
  onFileAccepted: (file: File) => void;
  isLoading?: boolean;
}

export default function ImageDropzone({ onFileAccepted, isLoading = false }: ImageDropzoneProps) {
  const [preview, setPreview] = useState<string | null>(null);
  const [fileName, setFileName] = useState<string | null>(null);

  const onDrop = useCallback(
    (acceptedFiles: File[]) => {
      const file = acceptedFiles[0];
      if (!file) return;

      // Create preview URL
      const previewUrl = URL.createObjectURL(file);
      setPreview(previewUrl);
      setFileName(file.name);
      onFileAccepted(file);
    },
    [onFileAccepted]
  );

  const clearPreview = () => {
    if (preview) URL.revokeObjectURL(preview);
    setPreview(null);
    setFileName(null);
  };

  const { getRootProps, getInputProps, isDragActive, isDragReject } = useDropzone({
    onDrop,
    accept: {
      'image/jpeg': ['.jpg', '.jpeg'],
      'image/png': ['.png'],
      'image/webp': ['.webp'],
    },
    maxSize: 10 * 1024 * 1024, // 10MB
    multiple: false,
    disabled: isLoading,
  });

  return (
    <div className="relative" id="image-dropzone">
      <div
        {...getRootProps()}
        className={`
          glass-card p-8 text-center cursor-pointer transition-all duration-300
          border-2 border-dashed
          ${isDragActive && !isDragReject
            ? 'border-brand-400 bg-brand-500/10 scale-[1.02]'
            : isDragReject
            ? 'border-danger-400 bg-danger-500/10'
            : 'border-gray-700 hover:border-gray-500 hover:bg-gray-800/30'
          }
          ${isLoading ? 'opacity-50 pointer-events-none' : ''}
        `}
      >
        <input {...getInputProps()} id="image-upload-input" />

        <AnimatePresence mode="wait">
          {preview ? (
            // Image Preview State
            <motion.div
              key="preview"
              initial={{ opacity: 0, scale: 0.95 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.95 }}
              className="space-y-4"
            >
              <div className="relative inline-block">
                <img
                  src={preview}
                  alt="Uploaded product"
                  className="max-h-48 rounded-xl shadow-lg shadow-black/30 mx-auto"
                />
                {!isLoading && (
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      clearPreview();
                    }}
                    className="absolute -top-2 -right-2 p-1 rounded-full bg-gray-800 border border-gray-700 hover:bg-gray-700 transition-colors"
                  >
                    <X className="w-4 h-4 text-gray-400" />
                  </button>
                )}
              </div>
              <div className="flex items-center justify-center gap-2 text-sm">
                {isLoading ? (
                  <>
                    <div className="w-4 h-4 border-2 border-brand-400/30 border-t-brand-400 rounded-full animate-spin" />
                    <span className="text-brand-300">Analyzing image...</span>
                  </>
                ) : (
                  <>
                    <CheckCircle className="w-4 h-4 text-success-400" />
                    <span className="text-gray-400">{fileName}</span>
                  </>
                )}
              </div>
            </motion.div>
          ) : isDragActive ? (
            // Drag Active State
            <motion.div
              key="drag"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="space-y-3 py-4"
            >
              <motion.div
                animate={{ y: [0, -8, 0] }}
                transition={{ repeat: Infinity, duration: 1.5 }}
              >
                <Upload className="w-10 h-10 text-brand-400 mx-auto" />
              </motion.div>
              <p className="text-brand-300 font-medium">Drop your image here!</p>
            </motion.div>
          ) : (
            // Default State
            <motion.div
              key="default"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="space-y-3 py-4"
            >
              <div className="inline-flex p-4 rounded-2xl bg-brand-500/10 mx-auto">
                <ImageIcon className="w-8 h-8 text-brand-400" />
              </div>
              <div>
                <p className="text-gray-300 font-medium">
                  Drop a product image here, or{' '}
                  <span className="text-brand-400 underline underline-offset-2">browse</span>
                </p>
                <p className="text-sm text-gray-500 mt-1">
                  JPEG, PNG, WebP up to 10MB
                </p>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
}

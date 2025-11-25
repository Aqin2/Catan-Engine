/*
 this code is gpted, too lazy to write myself
*/


import React, { useState } from "react";

interface FileUploadProps {
  uploadUrl: string; // e.g. "/api/upload"
}

const FileUpload: React.FC<FileUploadProps> = ({ uploadUrl }) => {
  const [file, setFile] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [message, setMessage] = useState("");

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      setFile(e.target.files[0]);
    }
  };

  const handleUpload = async () => {
    if (!file) {
      setMessage("Please select a file first.");
      return;
    }

    const formData = new FormData();
    formData.append("file", file);

    try {
      setIsUploading(true);
      setMessage("");

      const res = await fetch(uploadUrl, {
        method: "POST",
        body: formData,
      });

      if (!res.ok) {
        throw new Error("Upload failed");
      }

      const result = await res.json();
      setMessage(`✅ Uploaded successfully: ${result?.filename || ""}`);
    } catch (err: unknown) {
      setMessage("❌ Upload error");
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <div className="container mt-3">
      <h5>Upload a File</h5>

      <div className="mb-3">
        <input
          type="file"
          className="form-control"
          onChange={handleFileChange}
        />
      </div>

      <button
        className="btn btn-primary"
        onClick={handleUpload}
        disabled={isUploading}
      >
        {isUploading ? "Uploading..." : "Upload"}
      </button>

      {message && <div className="alert alert-info mt-3">{message}</div>}
    </div>
  );
};

export default FileUpload;

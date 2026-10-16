/**
 * Safely triggers a file download in the browser from a Blob or ArrayBuffer.
 * Handles DOM element attachment and delayed URL revocation for browser compatibility.
 * 
 * @param {Blob | ArrayBuffer | string} data - File data returned from API
 * @param {string} filename - Desired filename for download (e.g. 'report.pdf')
 * @param {string} mimeType - MIME type if data is raw text/buffer (default: 'application/pdf')
 */
export function triggerFileDownload(data, filename, mimeType = 'application/pdf') {
  if (!data) return;

  const blob = data instanceof Blob ? data : new Blob([data], { type: mimeType });
  const url = window.URL.createObjectURL(blob);
  const anchor = document.createElement('a');

  anchor.style.display = 'none';
  anchor.href = url;
  anchor.setAttribute('download', filename);

  document.body.appendChild(anchor);
  anchor.click();

  // Cleanup: Remove anchor from DOM and revoke object URL after delay
  // Delayed revocation prevents Chrome/Edge from aborting the download task
  setTimeout(() => {
    anchor.remove();
    window.URL.revokeObjectURL(url);
  }, 1000);
}

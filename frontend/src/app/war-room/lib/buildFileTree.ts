import type { FileNode } from "@/components/explorer/FileExplorer"

/**
 * Build a nested file-tree structure from a flat list of POSIX paths.
 * Pure function — no side-effects.
 */
export function buildFileTree(paths: string[]): FileNode {
    const root: FileNode = {
        name: 'project',
        path: 'project',
        type: 'directory',
        children: []
    };

    paths.forEach(path => {
        const parts = path.split('/');
        let currentNode = root;

        parts.forEach((part, index) => {
            if (!currentNode.children) currentNode.children = [];

            let child = currentNode.children.find(c => c.name === part);

            if (!child) {
                const isFile = index === parts.length - 1;
                const fullPath = parts.slice(0, index + 1).join('/');

                child = {
                    name: part,
                    path: fullPath,
                    type: isFile ? 'file' : 'directory',
                    children: isFile ? undefined : []
                };
                currentNode.children.push(child);
            }

            currentNode = child;
        });
    });

    return root;
}

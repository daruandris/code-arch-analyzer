import { TYPES, WEIGHTED_EDGE_TYPES } from './config.js';

export class GraphFilter {
    constructor(elements) {
        this.nodes = elements.filter(el => !el.data.source);
        this.edges = elements.filter(el => el.data.source);
        
        this.parentMap = {};
        this.childrenMap = {};
        
        this.edges.forEach(edge => {
            if (edge.data.label === 'contains') {
                this.parentMap[edge.data.target] = edge.data.source;
                if (!this.childrenMap[edge.data.source]) this.childrenMap[edge.data.source] = [];
                this.childrenMap[edge.data.source].push(edge.data.target);
            }
        });
    }

    process(config) {
        const { rootModuleId, toggles } = config;
        
        // 1. Határozzuk meg a fókusz csúcsokat
        let focusNodes = new Set(this.nodes.map(n => n.data.id));
        if (rootModuleId && rootModuleId !== "ALL") {
            focusNodes = this._getDescendants(rootModuleId);
            focusNodes.add(rootModuleId);
        }

        // 2. Csúcsok láthatóságának eldöntése
        const visibleNodeIds = new Set();
        this.nodes.forEach(node => {
            const type = node.data.type;
            const id = node.data.id;

            if (!focusNodes.has(id)) return;

            let isVisible = false;
            if (toggles.nodes.module && TYPES.MODULES.includes(type)) isVisible = true;
            if (toggles.nodes.class && TYPES.CLASSES.includes(type)) isVisible = true;
            if (toggles.nodes.func && TYPES.FUNCTIONS.includes(type)) isVisible = true;
            if (toggles.nodes.attr && TYPES.ATTRIBUTES.includes(type)) isVisible = true;
            if (toggles.nodes.ext && TYPES.EXTERNAL.includes(type)) isVisible = true;

            if (isVisible) visibleNodeIds.add(id);
        });

        // 3. Élek felgöngyölítése
        const resultingEdges = new Map();
        const resultingContains = [];

        this.edges.forEach(edge => {
            const { source, target, label, weight } = edge.data;
            
            // Contains élek szűrése
            if (label === 'contains') {
                if (toggles.edges.contains && visibleNodeIds.has(source) && visibleNodeIds.has(target)) {
                    resultingContains.push(edge);
                }
                return;
            }

            // Melyik élcsoport?
            const isImport = label === "imports";
            const isInherit = label === "inherits" || label === "implements";
            const isCallOrAI = WEIGHTED_EDGE_TYPES.includes(label) || label === "internal_api_call" || label === "process_spawn";

            if (isImport && !toggles.edges.imports) return;
            if (isInherit && !toggles.edges.inherits) return;
            if (isCallOrAI && !toggles.edges.calls) return;

            // Rollup: Ősök keresése
            const visibleSource = this._getVisibleAncestor(source, visibleNodeIds);
            const visibleTarget = this._getVisibleAncestor(target, visibleNodeIds);

            if (visibleSource && visibleTarget && visibleSource !== visibleTarget) {
                if (focusNodes.has(visibleSource) || focusNodes.has(visibleTarget)) {
                    // Határcsúcsokat is beemeljük
                    visibleNodeIds.add(visibleSource);
                    visibleNodeIds.add(visibleTarget);

                    const edgeKey = `${visibleSource}_${visibleTarget}_${label}`;
                    const edgeWeight = weight || 1;

                    if (resultingEdges.has(edgeKey)) {
                        resultingEdges.get(edgeKey).data.weight += edgeWeight;
                    } else {
                        resultingEdges.set(edgeKey, {
                            data: {
                                id: edgeKey,
                                source: visibleSource,
                                target: visibleTarget,
                                label: label,
                                weight: edgeWeight
                            }
                        });
                    }
                }
            }
        });

        const finalNodes = this.nodes.filter(n => visibleNodeIds.has(n.data.id));
        const finalEdges = [...resultingContains, ...Array.from(resultingEdges.values())];

        return [...finalNodes, ...finalEdges];
    }

    _getDescendants(nodeId, outSet = new Set()) {
        const children = this.childrenMap[nodeId] || [];
        children.forEach(child => {
            outSet.add(child);
            this._getDescendants(child, outSet);
        });
        return outSet;
    }

    _getVisibleAncestor(nodeId, visibleNodeIds) {
        let current = nodeId;
        while (current) {
            if (visibleNodeIds.has(current)) return current;
            current = this.parentMap[current];
        }
        return null;
    }
}
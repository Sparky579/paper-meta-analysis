import { useEffect, useRef, useState, useMemo } from 'react'
import * as d3 from 'd3'

const TemporalView = ({ data, detailedData, hierarchyData }) => {
    const svgRef = useRef(null)
    const containerRef = useRef(null)
    const [selectedCategory, setSelectedCategory] = useState(null)
    const [viewMode, setViewMode] = useState('aggregate') // 'aggregate' or 'detailed'
    const [selectedTag, setSelectedTag] = useState('')
    const [normalized, setNormalized] = useState(false) // New: normalization toggle

    // Flatten hierarchy for selection
    const hierarchyOptions = useMemo(() => {
        if (!hierarchyData) return []
        const options = []

        const traverse = (node, prefix = '') => {
            const name = node.name
            const fullName = prefix ? `${prefix} > ${name}` : name

            if (name !== 'Taxonomy') {
                options.push({ name, fullName, isLeaf: !node.children || node.children.every(c => !c.children) })
            }

            if (node.children) {
                node.children.forEach(child => traverse(child, fullName))
            }
        }

        traverse(hierarchyData)
        return options.sort((a, b) => a.fullName.localeCompare(b.fullName))
    }, [hierarchyData])

    // Get all available tags from detailedData
    const allTags = useMemo(() => {
        if (!detailedData || detailedData.length === 0) return []
        const tags = new Set()
        detailedData.forEach(d => {
            Object.keys(d).forEach(k => {
                if (k !== 'year') tags.add(k)
            })
        })
        return Array.from(tags).sort()
    }, [detailedData])

    // Filter detailed data for top tags if no specific tag selected
    const topTags = useMemo(() => {
        if (!detailedData || detailedData.length === 0) return []
        const totals = {}
        allTags.forEach(tag => totals[tag] = 0)
        detailedData.forEach(d => {
            allTags.forEach(tag => {
                totals[tag] += (d[tag] || 0)
            })
        })
        return Object.entries(totals)
            .sort((a, b) => b[1] - a[1])
            .slice(0, 10)
            .map(d => d[0])
    }, [detailedData, allTags])

    useEffect(() => {
        const currentData = viewMode === 'aggregate' ? data : detailedData
        if (!currentData || !currentData.length || !svgRef.current || !containerRef.current) return

        const container = containerRef.current
        const width = container.clientWidth
        const height = container.clientHeight
        const margin = { top: 20, right: 150, bottom: 40, left: 40 }
        const innerWidth = width - margin.left - margin.right
        const innerHeight = height - margin.top - margin.bottom

        const svg = d3.select(svgRef.current)
        svg.selectAll("*").remove()

        const g = svg.append("g")
            .attr("transform", `translate(${margin.left},${margin.top})`)

        // Determine keys
        let keys = []
        if (viewMode === 'aggregate') {
            keys = Object.keys(data[0]).filter(k => k !== 'year')
        } else {
            if (selectedTag) {
                const isLeaf = allTags.includes(selectedTag)

                if (isLeaf) {
                    keys = [selectedTag]
                } else {
                    const findLeaves = (node, targetName) => {
                        if (node.name === targetName) {
                            const leaves = []
                            const collect = (n) => {
                                if (!n.children || n.children.length === 0 || n.children.every(c => !c.children && typeof c.value === 'number')) {
                                    if (n.children) {
                                        n.children.forEach(c => leaves.push(c.name))
                                    } else {
                                        leaves.push(n.name)
                                    }
                                } else {
                                    n.children.forEach(collect)
                                }
                            }
                            collect(node)
                            return leaves
                        }
                        if (node.children) {
                            for (const child of node.children) {
                                const res = findLeaves(child, targetName)
                                if (res) return res
                            }
                        }
                        return null
                    }

                    const leaves = findLeaves(hierarchyData, selectedTag)
                    if (leaves) {
                        keys = leaves.filter(k => allTags.includes(k))
                        if (keys.length > 10) {
                            const totals = {}
                            keys.forEach(tag => totals[tag] = 0)
                            detailedData.forEach(d => {
                                keys.forEach(tag => {
                                    totals[tag] += (d[tag] || 0)
                                })
                            })
                            keys = Object.entries(totals)
                                .sort((a, b) => b[1] - a[1])
                                .slice(0, 10)
                                .map(d => d[0])
                        }
                    } else {
                        keys = [selectedTag]
                    }
                }
            } else {
                keys = topTags
            }
        }

        // Color palette
        const color = d3.scaleOrdinal()
            .domain(keys)
            .range(d3.schemeTableau10)

        // Stack data with optional normalization
        const stack = d3.stack()
            .keys(keys)
            .order(d3.stackOrderNone)
            .offset(normalized ? d3.stackOffsetExpand : d3.stackOffsetNone) // Normalize to 100%

        const series = stack(currentData)

        // Scales
        const x = d3.scaleLinear()
            .domain(d3.extent(currentData, d => d.year))
            .range([0, innerWidth])

        const y = d3.scaleLinear()
            .domain(normalized ? [0, 1] : [0, d3.max(series, d => d3.max(d, d => d[1]))])
            .range([innerHeight, 0])

        // Area generator
        const area = d3.area()
            .x(d => x(d.data.year))
            .y0(d => y(d[0]))
            .y1(d => y(d[1]))
            .curve(d3.curveMonotoneX)

        // Draw areas
        g.selectAll("path")
            .data(series)
            .join("path")
            .attr("fill", d => color(d.key))
            .attr("d", area)
            .attr("opacity", d => selectedCategory && selectedCategory !== d.key ? 0.2 : 0.9)
            .attr("cursor", "pointer")
            .on("click", (event, d) => {
                setSelectedCategory(selectedCategory === d.key ? null : d.key)
            })
            .append("title")
            .text(d => d.key)

        // Axes
        g.append("g")
            .attr("transform", `translate(0,${innerHeight})`)
            .call(d3.axisBottom(x).tickFormat(d3.format("d")))

        g.append("g")
            .call(d3.axisLeft(y).tickFormat(normalized ? d3.format(".0%") : d3.format("d")))

        // Legend
        const legend = svg.append("g")
            .attr("transform", `translate(${width - margin.right + 10}, ${margin.top})`)

        keys.forEach((key, i) => {
            const legendRow = legend.append("g")
                .attr("transform", `translate(0, ${i * 20})`)
                .style("cursor", "pointer")
                .on("click", () => {
                    setSelectedCategory(selectedCategory === key ? null : key)
                })

            legendRow.append("rect")
                .attr("width", 10)
                .attr("height", 10)
                .attr("fill", color(key))
                .attr("opacity", selectedCategory && selectedCategory !== key ? 0.2 : 1)

            legendRow.append("text")
                .attr("x", 15)
                .attr("y", 10)
                .attr("text-anchor", "start")
                .style("font-size", "10px")
                .style("font-family", "sans-serif")
                .text(key.length > 20 ? key.substring(0, 20) + '...' : key)
                .attr("opacity", selectedCategory && selectedCategory !== key ? 0.2 : 1)
                .append("title")
                .text(key)
        })

    }, [data, detailedData, hierarchyData, selectedCategory, viewMode, selectedTag, topTags, allTags, normalized])

    return (
        <div className="vis-container" ref={containerRef}>
            <div className="vis-header">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <h2>Temporal Evolution</h2>
                    <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
                        <select value={viewMode} onChange={e => setViewMode(e.target.value)}>
                            <option value="aggregate">Aggregate Categories</option>
                            <option value="detailed">Detailed Tags</option>
                        </select>

                        {viewMode === 'detailed' && (
                            <select
                                value={selectedTag}
                                onChange={e => setSelectedTag(e.target.value)}
                                style={{ maxWidth: '200px' }}
                            >
                                <option value="">Top 10 Trending</option>
                                {hierarchyOptions.map(opt => (
                                    <option key={opt.name} value={opt.name}>
                                        {opt.fullName}
                                    </option>
                                ))}
                            </select>
                        )}

                        <label style={{ fontSize: '0.9rem', display: 'flex', alignItems: 'center', gap: '5px' }}>
                            <input
                                type="checkbox"
                                checked={normalized}
                                onChange={e => setNormalized(e.target.checked)}
                            />
                            Normalize (100%)
                        </label>
                    </div>
                </div>
                <p style={{ fontSize: '0.9rem', color: '#666' }}>
                    {viewMode === 'aggregate'
                        ? (normalized ? "Showing normalized proportions of tags per category." : "Showing aggregate counts of tags per category over time.")
                        : selectedTag
                            ? `Showing evolution of "${selectedTag}" and its sub-tags${normalized ? ' (normalized)' : ''}`
                            : `Showing top 10 most frequent tags over time${normalized ? ' (normalized)' : ''}.`}
                </p>
            </div>
            <div style={{ flex: 1, minHeight: 0 }}>
                <svg ref={svgRef} width="100%" height="100%" style={{ overflow: 'visible' }} />
            </div>
        </div>
    )
}

export default TemporalView

/********************************************************************************
 *                                                                              *
 * This file is part of IfcOpenShell.                                           *
 *                                                                              *
 * IfcOpenShell is free software: you can redistribute it and/or modify         *
 * it under the terms of the Lesser GNU General Public License as published by  *
 * the Free Software Foundation, either version 3.0 of the License, or          *
 * (at your option) any later version.                                          *
 *                                                                              *
 * IfcOpenShell is distributed in the hope that it will be useful,              *
 * but WITHOUT ANY WARRANTY; without even the implied warranty of               *
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the                 *
 * Lesser GNU General Public License for more details.                          *
 *                                                                              *
 * You should have received a copy of the Lesser GNU General Public License     *
 * along with this program. If not, see <http://www.gnu.org/licenses/>.         *
 *                                                                              *
 ********************************************************************************/

// This file was generated with the assistance of an AI coding tool.
// Recursive typed comparison and hashing of ordered IFC attributes (format v2).
#include "file.h"
#include "instance_data.h"
#define XXH_INLINE_ALL
#define XXH_NAMESPACE ifcopenshell_XXH_
#include "third_party/xxhash.h"
#include <algorithm>
#include <cmath>
#include <cstring>
#include <iomanip>
#include <set>
#include <sstream>
#include <type_traits>
#include <unordered_map>
#include <unordered_set>

namespace ifcopenshell {
namespace {
// Qualify by the entity declaring the inverse, including schema-specific spellings.
// Taken from: https://github.com/buildingSMART/ifc-gherkin-rules/blob/development/features/steps/steps/model_traversal.py#L25-L26
static const std::set<std::pair<std::string, std::string>> allow = {
    {"IfcActorRole", "HasExternalReference"},
    {"IfcAppliedValue", "HasExternalReference"},
    {"IfcApproval", "ApprovedResources"},
    {"IfcApproval", "HasExternalReferences"},
    {"IfcApproval", "IsRelatedWith"},
    {"IfcApproval", "Relates"},
    {"IfcConstraint", "HasExternalReferences"},
    {"IfcConstraint", "IsRelatedWith"},
    {"IfcConstraint", "PropertiesForConstraint"},
    {"IfcContextDependentUnit", "HasExternalReference"},
    {"IfcConversionBasedUnit", "HasExternalReference"},
    {"IfcCoordinateReferenceSystem", "HasCoordinateOperation"},
    {"IfcCoordinateReferenceSystem", "WellKnownText"},
    {"IfcDocumentInformation", "IsPointedTo"},
    {"IfcDocumentInformation", "IsPointer"},
    {"IfcExternalReference", "ExternalReferenceForResources"},
    {"IfcGeometricRepresentationContext", "HasCoordinateOperation"},
    {"IfcGeometricRepresentationContext", "HasSubContexts"},
    {"IfcMaterial", "HasRepresentation"},
    {"IfcMaterial", "IsRelatedWith"},
    {"IfcMaterial", "RelatesTo"},
    {"IfcMaterialDefinition", "HasExternalReferences"},
    {"IfcMaterialDefinition", "HasProperties"},
    {"IfcOrganization", "IsRelatedBy"},
    {"IfcOrganization", "Relates"},
    {"IfcPhysicalQuantity", "HasExternalReferences"},
    {"IfcProductDefinitionShape", "HasShapeAspects"},
    {"IfcProfileDef", "HasExternalReference"},
    {"IfcProfileDef", "HasProperties"},
    {"IfcProperty", "HasApprovals"},
    {"IfcProperty", "HasConstraints"},
    {"IfcProperty", "PropertyDependsOn"},
    {"IfcProperty", "PropertyForDependance"},
    {"IfcPropertyAbstraction", "HasExternalReferences"},
    {"IfcRepresentation", "LayerAssignments"},
    {"IfcRepresentationItem", "LayerAssignment"},
    {"IfcRepresentationItem", "LayerAssignments"},
    {"IfcRepresentationItem", "StyledByItem"},
    {"IfcRepresentationMap", "HasShapeAspects"},
    {"IfcShapeAspect", "HasExternalReferences"},
    {"IfcTessellatedFaceSet", "HasColours"},
    {"IfcTessellatedFaceSet", "HasTextures"},
    {"IfcTimeSeries", "HasExternalReference"},
};
template <typename T> struct is_vector : std::false_type {};
template <typename T> struct is_vector<std::vector<T>> : std::true_type {};
template <typename T>
constexpr bool empty = std::is_same_v<T, empty_aggregate> || std::is_same_v<T, empty_aggregate_of_aggregate>;
using Ordinals = std::unordered_map<uint32_t, uint64_t>;
template <typename T> int order(const T &a, const T &b) {
    return std::less<T>{}(a, b) ? -1 : (std::less<T>{}(b, a) ? 1 : 0);
}
size_t attribute_count(express::base e) {
    auto *d = e.declaration().as_entity();
    return d ? d->attribute_count() : 1;
}
// Scalars and aggregates are consumed synchronously within this callback's lifetime:
// in-memory values are borrowed, while fetched RocksDB values live until it returns.
struct Attribute {
    express::base instance;
    size_t index;
    template <typename F> auto apply(F &&f) const {
        auto *d = instance.declaration().as_entity();
        if (d && d->derived()[index]) return f(derived{});
        return instance.get_attribute_value(index).apply_visitor(std::forward<F>(f));
    }
};
// These ranks preserve v2 ordering; the comparer never constructs an encoded stream.
template <typename T> int kind(const T &v) {
    if constexpr (std::is_same_v<T, blank>) return 2;
    else if constexpr (std::is_same_v<T, derived>) return 3;
    else if constexpr (std::is_same_v<T, bool>) return 4;
    else if constexpr (std::is_same_v<T, int64_t>) return 5;
    else if constexpr (std::is_same_v<T, double>) return 6;
    else if constexpr (std::is_same_v<T, std::string>) return 7;
    else if constexpr (std::is_same_v<T, enumeration_reference>) return 8;
    else if constexpr (std::is_same_v<T, boost::logic::tribool>) return boost::logic::indeterminate(v) ? 9 : 4;
    else if constexpr (std::is_same_v<T, boost::dynamic_bitset<>>) return 10;
    else if constexpr (std::is_same_v<T, express::base>)
        return !v ? 2 : (v.id() && v.declaration().as_entity() ? 12 : 13);
    else if constexpr (is_vector<T>::value || empty<T>) return 16;
    else throw std::runtime_error("Unresolved reference in loaded model");
}
// Forward-tree identity uses traversal ordinals, not STEP IDs. Inverse edges are
// excluded from comparison keys to avoid recursive sorting.
struct Compare {
    // Instances already visited by the rooted sweep keep their existing ordinals.
    const Ordinals &anchors;
    Ordinals seen[2];
    uint64_t enter(express::base e, int side) {
        auto a = anchors.find(e.id());
        if (a != anchors.end()) return a->second;
        auto [it, fresh] = seen[side].emplace(e.id(), anchors.size() + seen[side].size() + 1);
        return fresh ? 0 : it->second;
    }
    int attributes(express::base a, express::base b) {
        if (auto c = order(a.declaration().index_in_schema(), b.declaration().index_in_schema())) return c;
        for (size_t i = 0; i < attribute_count(a); ++i) {
            int c = Attribute{a, i}.apply([&](const auto &lhs) {
                return Attribute{b, i}.apply([&](const auto &rhs) { return value(lhs, rhs); });
            });
            if (c) return c;
        }
        return 0;
    }
    int node(express::base a, express::base b) {
        auto x = enter(a, 0), y = enter(b, 1);
        if (x || y) return x && y ? order(x, y) : order(bool(x), bool(y));
        return attributes(a, b);
    }
    template <typename A, typename B> int value(const A &a, const B &b) {
        if (auto c = order(kind(a), kind(b))) return c;
        if constexpr (is_vector<A>::value && is_vector<B>::value) {
            // Compare elements lexicographically; an equal shorter prefix sorts first.
            // mismatch compares each pair once: reference visits update the two ordinal maps.
            int c = 0;
            std::mismatch(a.begin(), a.end(), b.begin(), b.end(), [&](const auto &x, const auto &y) {
                c = value(x, y);
                return c == 0;
            });
            return c ? c : order(a.size(), b.size());
        } else if constexpr (empty<A> || empty<B>) {
            if constexpr (is_vector<A>::value) return a.empty() ? 0 : 1;
            else if constexpr (is_vector<B>::value) return b.empty() ? 0 : -1;
            else return 0;
        } else if constexpr (!std::is_same_v<A, B>) {
            if constexpr ((std::is_same_v<A, bool> || std::is_same_v<A, boost::logic::tribool>) &&
                          (std::is_same_v<B, bool> || std::is_same_v<B, boost::logic::tribool>))
                return order(bool(a), bool(b));
            else if constexpr ((std::is_same_v<A, blank> || std::is_same_v<A, express::base>) &&
                               (std::is_same_v<B, blank> || std::is_same_v<B, express::base>))
                return 0; // Two representations of null.
            else throw std::logic_error("Comparison kind has inconsistent value types");
        }
        else if constexpr (std::is_same_v<A, express::base>)
            return !a ? 0 : (kind(a) == 12 ? node(a, b) : attributes(a, b));
        else if constexpr (std::is_same_v<A, enumeration_reference>)
            return order(std::make_pair(a.enumeration()->index_in_schema(), a.index()),
                         std::make_pair(b.enumeration()->index_in_schema(), b.index()));
        else if constexpr (std::is_same_v<A, boost::logic::tribool>)
            return boost::logic::indeterminate(a) ? 0 : order(bool(a), bool(b));
        else if constexpr (std::is_same_v<A, boost::dynamic_bitset<>>) {
            // Bit strings compare lexicographically, rather than as binary integers.
            for (size_t i = 0; i < (std::min)(a.size(), b.size()); ++i)
                if (auto c = order(bool(a[a.size() - 1 - i]), bool(b[b.size() - 1 - i]))) return c;
            return order(a.size(), b.size());
        } else if constexpr (std::is_same_v<A, double>) {
            // All NaNs form one equivalence class after ordinary numbers.
            return std::isnan(a) || std::isnan(b) ? order(std::isnan(a), std::isnan(b)) : order(a, b);
        } else if constexpr (std::is_same_v<A, bool> || std::is_same_v<A, int64_t> || std::is_same_v<A, std::string>)
            return order(a, b);
        else return 0;
    }
};
bool tree_less(express::base a, express::base b, const Ordinals &anchors) {
    return a != b && Compare{anchors}.node(a, b) < 0;
}
// Only hashing knows the byte format: one-byte tags, unsigned LEB128 metadata,
// zigzag LEB128 integers, binary64 reals, and packed binary values (MSB first).
// References are supplied by the rooted or forward-only walker.
struct Digest {
    hash_algorithm algorithm;
    XXH3_state_t state;
    std::string out;
    explicit Digest(hash_algorithm a = hash_algorithm::xxhash_h3_128) : algorithm(a) {
        if (algorithm == hash_algorithm::xxhash_h3_64) XXH3_64bits_reset(&state);
        else XXH3_128bits_reset(&state);
    }
    void flush() {
        if (algorithm == hash_algorithm::xxhash_h3_64) XXH3_64bits_update(&state, out.data(), out.size());
        else XXH3_128bits_update(&state, out.data(), out.size());
        out.clear();
    }
    void check() {
        if (out.size() >= 65536) flush();
    }
    void byte(int n) { out += static_cast<char>(n); }
    void number(uint64_t n) {
        while (n >= 128) {
            byte((n & 127) | 128);
            n >>= 7;
        }
        byte(n);
    }
    void text(const std::string &s) {
        number(s.size());
        out += s;
    }
    template <typename F> void attributes(express::base e, F &ref) {
        byte(11);
        number(e.declaration().index_in_schema());
        for (size_t i = 0; i < attribute_count(e); ++i) Attribute{e, i}.apply([&](const auto &v) { value(v, ref); });
        byte(1);
        check();
    }
    template <typename T, typename F> void value(const T &v, F &ref) {
        byte(kind(v));
        if constexpr (std::is_same_v<T, express::base>) {
            if (v) {
                if (kind(v) == 12) ref(v);
                else attributes(v, ref);
            }
        } else if constexpr (std::is_same_v<T, int64_t>) number((uint64_t(v) << 1) ^ uint64_t(-(v < 0)));
        else if constexpr (std::is_same_v<T, bool>) byte(v);
        else if constexpr (std::is_same_v<T, boost::logic::tribool>) {
            if (!boost::logic::indeterminate(v)) byte(bool(v));
        } else if constexpr (std::is_same_v<T, double>) {
            // Keep binary64 payloads little-endian on every target.
            double normalized = v == 0 ? 0. : v;
            uint64_t bits = 0x7ff8000000000000;
            if (!std::isnan(v)) std::memcpy(&bits, &normalized, 8);
            for (unsigned i = 0; i < 64; i += 8) byte(bits >> i);
        } else if constexpr (std::is_same_v<T, std::string>) text(v);
        else if constexpr (std::is_same_v<T, enumeration_reference>) {
            number(v.enumeration()->index_in_schema());
            number(v.index());
        } else if constexpr (std::is_same_v<T, boost::dynamic_bitset<>>) {
            number(v.size());
            for (size_t i = 0; i < v.size(); i += 8) {
                int packed = 0;
                for (size_t j = 0; j < 8 && i + j < v.size(); ++j)
                    if (v[v.size() - 1 - i - j]) packed |= 1 << (7 - j);
                byte(packed);
            }
        } else if constexpr (is_vector<T>::value) {
            number(v.size());
            for (const auto &x : v) value(x, ref);
            byte(0);
        } else if constexpr (empty<T>) {
            number(0);
            byte(0);
        }
        check();
    }
    std::string finish(bool raw = false) {
        flush();
        XXH128_canonical_t canonical;
        if (raw) XXH128_canonicalFromHash(&canonical, XXH3_128bits_digest(&state));
        if (raw) return std::string(reinterpret_cast<const char *>(canonical.digest), 16);
        std::ostringstream s;
        s << std::hex << std::setfill('0');
        if (algorithm == hash_algorithm::xxhash_h3_64) s << std::setw(16) << XXH3_64bits_digest(&state);
        else {
            auto h = XXH3_128bits_digest(&state);
            s << std::setw(16) << h.high64 << std::setw(16) << h.low64;
        }
        return s.str();
    }
};
// Forward-only trees use the same ordinal identity rules as comparison keys.
struct ForwardHash {
    Digest digest;
    const Ordinals &anchors;
    Ordinals seen;
    void node(express::base e) {
        auto a = anchors.find(e.id());
        if (a != anchors.end()) {
            digest.byte(15);
            digest.number(a->second);
            return;
        }
        auto [it, fresh] = seen.emplace(e.id(), anchors.size() + seen.size() + 1);
        if (!fresh) {
            digest.byte(15);
            digest.number(it->second);
            return;
        }
        digest.byte(14);
        auto ref = [&](express::base child) { node(child); };
        digest.attributes(e, ref);
    }
};
struct Inverse {
    uint64_t index;
    std::vector<express::base> targets;
};
// Streams the schema and ordered entity definitions into XXH3 in 64 KiB chunks.
// Sensitive mode emits (STEP ID, type, values); agnostic mode emits rooted trees,
// ordinal revisits, allowlisted inverses, and a sorted multiset of orphan-tree hashes.
// Optional header entities follow the model after a header event.
struct Fingerprint {
    file &model;
    Digest digest;
    // Traversal-aware ordinals assigned during walk(); absence means unvisited from IfcRoot.
    Ordinals seen;
    // Freeze instances in STEP ID order; traversal ordinals are recorded separately.
    std::vector<express::base> instances;
    std::unordered_map<uint32_t, std::vector<Inverse>> inverses;
    Fingerprint(file &f, hash_algorithm a) : model(f), digest(a) {
        for (const auto &p : model) instances.push_back(p.second);
        std::sort(instances.begin(), instances.end(), [](auto a, auto b) { return a.id() < b.id(); });
    }
    void walk(express::base e) {
        auto [it, fresh] = seen.emplace(e.id(), seen.size() + 1);
        if (!fresh) {
            digest.byte(15);
            digest.number(it->second);
            return;
        }
        digest.byte(14);
        auto ref = [&](express::base child) { walk(child); };
        digest.attributes(e, ref);
        for (auto &inv : inverses[e.id()]) {
            digest.byte(18);
            digest.number(inv.index);
            digest.number(inv.targets.size());
            std::stable_sort(inv.targets.begin(), inv.targets.end(),
                             [&](auto a, auto b) { return tree_less(a, b, seen); });
            for (const auto &child : inv.targets) walk(child);
            digest.byte(0);
        }
        digest.byte(17);
    }
    std::string run(bool agnostic, bool header) {
        digest.out = std::string("IFCH\x02", 5);
        digest.byte(21);
        digest.text(model.schema()->name());
        auto ids = [&](express::base e) { digest.number(e.id()); };
        if (!agnostic) {
            for (const auto &e : instances) {
                digest.byte(14);
                digest.number(e.id());
                digest.attributes(e, ids);
            }
        } else {
            // Resolve qualified declarations once; inherited lists contain the same inverse pointers.
            std::unordered_set<const inverse_attribute *> allowed;
            for (auto *e : model.schema()->entities())
                for (auto *inv : e->inverse_attributes())
                    if (allow.count({e->name(), inv->name()})) allowed.insert(inv);
            std::unordered_map<const entity *, std::vector<std::pair<uint64_t, const inverse_attribute *>>> plan;
            for (auto *e : model.schema()->entities()) {
                auto attrs = e->all_inverse_attributes();
                for (size_t i = 0; i < attrs.size(); ++i)
                    if (allowed.count(attrs[i])) plan[e].push_back({i, attrs[i]});
            }
            for (const auto &e : instances)
                for (const auto &p : plan[e.declaration().as_entity()]) {
                    auto *inv = p.second;
                    auto targets =
                        model.get_inverse(e.id(), inv->entity_reference(),
                                          inv->entity_reference()->attribute_index(inv->attribute_reference()));
                    inverses[e.id()].push_back({p.first, {targets.begin(), targets.end()}});
                }
            auto roots = model.instances_by_type("IfcRoot");
            Ordinals no_anchors;
            // Sort by GUID first (normally unique), falling back to forward-tree comparison.
            std::stable_sort(roots.begin(), roots.end(), [&](auto a, auto b) {
                auto x = a.get_attribute_value(0), y = b.get_attribute_value(0);
                std::string ga = x.isNull() ? "" : static_cast<std::string>(x),
                            gb = y.isNull() ? "" : static_cast<std::string>(y);
                return ga != gb ? ga < gb : tree_less(a, b, no_anchors);
            });
            for (const auto &e : roots)
                if (!seen.count(e.id())) walk(e);
            std::vector<std::string> extras;
            for (const auto &e : instances)
                if (!seen.count(e.id())) {
                    ForwardHash forward{Digest{}, seen, {}};
                    forward.node(e);
                    extras.push_back(forward.digest.finish(true));
                }
            std::sort(extras.begin(), extras.end());
            digest.byte(19);
            digest.number(extras.size());
            for (const auto &d : extras) {
                digest.out += d;
                digest.check();
            }
        }
        if (header) {
            // Header entities have no STEP IDs; append their typed attributes in SPF order.
            digest.byte(20);
            for (auto e : std::initializer_list<express::base>{
                     model.header().file_description(), model.header().file_name(), model.header().file_schema()})
                digest.attributes(e, ids);
        }
        return digest.finish();
    }
};
} // namespace
std::string file::hash(hash_mode algo, hash_algorithm hash_algo, bool include_header) {
    if (algo != hash_mode::id_sensitive && algo != hash_mode::id_agnostic)
        throw std::invalid_argument("Unknown model hash mode");
    if (hash_algo != hash_algorithm::xxhash_h3_64 && hash_algo != hash_algorithm::xxhash_h3_128)
        throw std::invalid_argument("Unknown model hash algorithm");
    if (!schema()) throw std::runtime_error("Hashing requires an initialized IFC model");
    return Fingerprint(*this, hash_algo).run(algo == hash_mode::id_agnostic, include_header);
}
} // namespace ifcopenshell
